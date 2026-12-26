"""Authentication and investigation-case API regression tests."""
from __future__ import annotations
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from pfin_server.database import get_db
from pfin_server.main import create_app
from pfin_server.models import Base, User
from pfin_server.security import hash_password


class PFINServerAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.session_factory = sessionmaker(bind=cls.engine, autoflush=False, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()

    def setUp(self):
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        self.password = "pfin-test-" + uuid4().hex
        self.new_password = "pfin-next-" + uuid4().hex
        with self.session_factory() as db:
            admin = User(
                email="admin@example.test", display_name="PFIN Administrator",
                password_hash=hash_password(self.password), role="admin",
                is_active=True, must_change_password=False,
            )
            investigator = User(
                email="investigator@example.test", display_name="Investigator One",
                password_hash=hash_password(self.password), role="investigator",
                is_active=True, must_change_password=False,
            )
            second = User(
                email="second@example.test", display_name="Investigator Two",
                password_hash=hash_password(self.password), role="investigator",
                is_active=True, must_change_password=False,
            )
            viewer = User(
                email="viewer@example.test", display_name="Read Only",
                password_hash=hash_password(self.password), role="viewer",
                is_active=True, must_change_password=False,
            )
            db.add_all([admin, investigator, second, viewer])
            db.commit()
            self.admin_id = str(admin.id)
            self.investigator_id = str(investigator.id)
            self.second_id = str(second.id)

        app = create_app(web_directory=Path(__file__).resolve().parents[1] / "web")
        def override_get_db():
            session = self.session_factory()
            try:
                yield session
            finally:
                session.close()
        app.dependency_overrides[get_db] = override_get_db
        self.app = app
        self.client = TestClient(app, base_url="https://pfin.test")

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()
        Base.metadata.drop_all(self.engine)

    def login(self, email):
        response = self.client.post(
            "/api/v1/auth/login", json={"email": email, "password": self.password}
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["user"]

    def headers(self):
        csrf = self.client.cookies.get("pfin_csrf")
        self.assertTrue(csrf)
        return {"X-CSRF-Token": csrf}

    def create_case(self, assigned_to=None):
        payload = {
            "title": "Quarterly reconciliation review",
            "summary": "Review variance and supporting documentation.",
            "description": "Record evidence references and follow-up actions.",
            "priority": "high",
        }
        if assigned_to:
            payload["assigned_to"] = assigned_to
        response = self.client.post("/api/v1/cases", json=payload, headers=self.headers())
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_unauthenticated_and_csrf_requests_are_rejected(self):
        self.assertEqual(self.client.get("/api/v1/cases").status_code, 401)
        self.login("admin@example.test")
        response = self.client.post("/api/v1/cases", json={"title": "No CSRF token"})
        self.assertEqual(response.status_code, 403)

    def test_investigator_scope_and_assignment_permissions(self):
        self.login("admin@example.test")
        case = self.create_case(self.investigator_id)
        self.client.cookies.clear()
        self.login("investigator@example.test")
        self.assertEqual(self.client.get("/api/v1/cases").json()["total"], 1)
        updated = self.client.patch(
            "/api/v1/cases/" + case["id"], json={"status": "in_progress"},
            headers=self.headers(),
        )
        self.assertEqual(updated.status_code, 200)
        reassignment = self.client.patch(
            "/api/v1/cases/" + case["id"], json={"assigned_to": self.second_id},
            headers=self.headers(),
        )
        self.assertEqual(reassignment.status_code, 403)
        self.client.cookies.clear()
        self.login("second@example.test")
        self.assertEqual(self.client.get("/api/v1/cases/" + case["id"]).status_code, 404)

    def test_viewer_is_read_only(self):
        self.login("admin@example.test")
        case = self.create_case()
        self.client.cookies.clear()
        self.login("viewer@example.test")
        self.assertEqual(self.client.get("/api/v1/cases/" + case["id"]).status_code, 200)
        created = self.client.post(
            "/api/v1/cases", json={"title": "Viewer cannot create"},
            headers=self.headers(),
        )
        self.assertEqual(created.status_code, 403)
        updated = self.client.patch(
            "/api/v1/cases/" + case["id"], json={"status": "closed"},
            headers=self.headers(),
        )
        self.assertEqual(updated.status_code, 403)

    def test_admin_provisions_named_user_and_temporary_password_must_change(self):
        self.login("admin@example.test")
        created = self.client.post(
            "/api/v1/users",
            json={
                "email": "new.user@example.test", "display_name": "New Investigator",
                "password": self.new_password, "role": "investigator",
            },
            headers=self.headers(),
        )
        self.assertEqual(created.status_code, 201, created.text)
        account = created.json()
        self.assertTrue(account["must_change_password"])
        self.assertNotIn("password_hash", account)
        self.client.cookies.clear()
        login = self.client.post(
            "/api/v1/auth/login",
            json={"email": "new.user@example.test", "password": self.new_password},
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/cases").status_code, 403)
        changed = self.client.post(
            "/api/v1/auth/password",
            json={
                "current_password": self.new_password,
                "new_password": "pfin-permanent-" + uuid4().hex,
            },
            headers=self.headers(),
        )
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(self.client.get("/api/v1/cases").status_code, 200)

    def test_last_active_admin_cannot_be_deactivated(self):
        self.login("admin@example.test")
        response = self.client.patch(
            "/api/v1/users/" + self.admin_id, json={"is_active": False},
            headers=self.headers(),
        )
        self.assertEqual(response.status_code, 409)

    def test_search_pagination_and_audit_timeline(self):
        self.login("admin@example.test")
        case = self.create_case()
        filtered = self.client.get(
            "/api/v1/cases", params={"q": "Quarterly", "status": "open", "page": 1, "page_size": 1}
        )
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.json()["total"], 1)
        self.assertEqual(len(filtered.json()["items"]), 1)
        events = self.client.get("/api/v1/cases/" + case["id"] + "/events")
        self.assertEqual(events.status_code, 200)
        self.assertIn("case.created", [event["action"] for event in events.json()["items"]])

    def test_logout_revokes_server_session(self):
        self.login("admin@example.test")
        signed_out = self.client.post("/api/v1/auth/logout", headers=self.headers())
        self.assertEqual(signed_out.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/auth/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
