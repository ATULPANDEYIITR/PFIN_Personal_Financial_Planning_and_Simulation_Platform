"""PostgreSQL runtime integration check (enabled when PFIN_DATABASE_URL is set)."""
from __future__ import annotations

import os
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete

from pfin_server.database import get_session_factory
from pfin_server.main import create_app
from pfin_server.models import AuditEvent, InvestigationCase, User, UserSession
from pfin_server.security import hash_password


@unittest.skipUnless(os.getenv("PFIN_DATABASE_URL"), "PostgreSQL service is not configured")
class PostgreSQLRuntimeTests(unittest.TestCase):
    def test_named_login_case_persistence_and_audit(self):
        factory = get_session_factory()
        suffix = uuid4().hex[:12]
        email = "pfin-integration-" + suffix + "@example.test"
        password = "pfin-postgres-" + uuid4().hex

        with factory() as db:
            self.assertEqual(db.bind.dialect.name, "postgresql")
            account = User(
                email=email,
                display_name="PostgreSQL Integration Account",
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
                must_change_password=False,
            )
            db.add(account)
            db.commit()
            user_id = account.id

        client = TestClient(create_app(), base_url="https://pfin-postgres.test")
        case_id = None
        try:
            login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
            self.assertEqual(login.status_code, 200, login.text)
            csrf = client.cookies.get("pfin_csrf")
            created = client.post(
                "/api/v1/cases",
                json={
                    "title": "PostgreSQL persistence validation",
                    "summary": "Created by the PostgreSQL API integration test.",
                    "description": "The case and its audit record must be committed to PostgreSQL.",
                    "priority": "normal",
                },
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(created.status_code, 201, created.text)
            case_id = created.json()["id"]
            loaded = client.get("/api/v1/cases/" + case_id)
            self.assertEqual(loaded.status_code, 200, loaded.text)
            self.assertEqual(loaded.json()["title"], "PostgreSQL persistence validation")
            events = client.get("/api/v1/cases/" + case_id + "/events")
            self.assertEqual(events.status_code, 200, events.text)
            self.assertTrue(any(event["action"] == "case.created" for event in events.json()["items"]))
        finally:
            client.close()
            with factory() as db:
                if case_id:
                    from uuid import UUID
                    db.execute(delete(AuditEvent).where(AuditEvent.resource_id == UUID(case_id)))
                    db.execute(delete(InvestigationCase).where(InvestigationCase.id == UUID(case_id)))
                db.execute(delete(UserSession).where(UserSession.user_id == user_id))
                db.execute(delete(AuditEvent).where(AuditEvent.actor_id == user_id))
                db.execute(delete(User).where(User.id == user_id))
                db.commit()


if __name__ == "__main__":
    unittest.main()
