"""Authentication, CSRF and role dependencies."""

from __future__ import annotations

from dataclasses import dataclass
import secrets

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from .database import get_db
from .models import User, UserSession, utc_now
from .security import token_digest


@dataclass(frozen=True)
class AuthContext:
    user: User
    session: UserSession


def get_current_auth(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign-in required")

    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == token_digest(raw_token))
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is invalid or expired")
    # PostgreSQL preserves timezone-aware timestamps; SQLite test adapters may
    # return naive datetimes for DateTime(timezone=True), so normalize before compare.
    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        from datetime import UTC
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= utc_now():
        db.delete(session)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is invalid or expired")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active:
        db.delete(session)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account is unavailable")

    return AuthContext(user=user, session=session)


def get_signed_in_auth(
    auth: AuthContext = Depends(get_current_auth),
) -> AuthContext:
    if auth.user.must_change_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Change your temporary password before using PFIN",
        )
    return auth


def require_csrf(
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
) -> AuthContext:
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_token = request.headers.get("x-csrf-token", "")
    if (
        not cookie_token
        or not header_token
        or not secrets.compare_digest(cookie_token, header_token)
        or not secrets.compare_digest(token_digest(cookie_token), auth.session.csrf_token_hash)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
    return auth


def require_roles(*roles: str):
    def dependency(auth: AuthContext = Depends(get_signed_in_auth)) -> AuthContext:
        if roles and auth.user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return auth

    return dependency
