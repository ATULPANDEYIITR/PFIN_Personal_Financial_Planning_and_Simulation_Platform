"""SQLAlchemy engine and request-scoped database sessions."""

from __future__ import annotations

import os
from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def database_url() -> str:
    value = os.getenv("PFIN_DATABASE_URL", "").strip()
    if not value:
        raise RuntimeError(
            "PFIN_DATABASE_URL is required. Configure PostgreSQL in .env and start "
            "the service with Docker Compose."
        )
    return value


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    url = database_url()
    options: dict[str, object] = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        options["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **options)


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
