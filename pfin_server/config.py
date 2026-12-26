"""Environment-backed settings for the PFIN server."""

from __future__ import annotations

import os


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def session_ttl_hours() -> int:
    try:
        value = int(os.getenv("PFIN_SESSION_TTL_HOURS", "12"))
    except ValueError as exc:
        raise RuntimeError("PFIN_SESSION_TTL_HOURS must be an integer") from exc
    if not 1 <= value <= 168:
        raise RuntimeError("PFIN_SESSION_TTL_HOURS must be between 1 and 168")
    return value


SESSION_COOKIE_NAME = "pfin_session"
CSRF_COOKIE_NAME = "pfin_csrf"
COOKIE_SECURE = _env_bool("PFIN_COOKIE_SECURE", True)
SESSION_TTL_HOURS = session_ttl_hours()
