"""FastAPI application entry point and same-origin static hosting."""

from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from .auth import router as auth_router
from .cases import router as cases_router
from .database import get_db
from .users import router as users_router


def create_app(web_directory: str | Path | None = None) -> FastAPI:
    app = FastAPI(
        title="PFIN Identity and Investigation API",
        version="1.2.0",
        description=(
            "Named-user authentication, role-based permissions and PostgreSQL-backed "
            "investigation case management for PFIN."
        ),
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'self'; form-action 'self'; "
            "script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
            "connect-src 'self'; worker-src 'self'; manifest-src 'self'; "
            "object-src 'none'; frame-ancestors 'none'"
        )
        return response

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(users_router, prefix="/api/v1")
    app.include_router(cases_router, prefix="/api/v1")

    @app.get("/health/live", tags=["operations"])
    def live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready", tags=["operations"])
    def ready(db: Session = Depends(get_db)):
        try:
            db.execute(text("SELECT 1"))
        except Exception:
            return JSONResponse(status_code=503, content={"status": "not_ready"})
        return {"status": "ready", "database": "available"}

    static_root = Path(web_directory) if web_directory else Path(__file__).resolve().parent.parent / "web"
    if static_root.exists():
        app.mount("/", StaticFiles(directory=str(static_root), html=True), name="web")
    return app


app = create_app()
