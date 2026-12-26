"""Named-user sign-in, opaque sessions, CSRF and password changes."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .audit import record_event
from .config import COOKIE_SECURE, CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, SESSION_TTL_HOURS
from .database import get_db
from .dependencies import AuthContext, get_current_auth, require_csrf
from .models import User, UserSession, utc_now
from .schemas import LoginInput, PasswordChangeInput
from .security import hash_password, new_secret, token_digest, verify_dummy_password, verify_password


router = APIRouter(prefix="/auth", tags=["authentication"])


def public_user(user: User) -> dict[str, object]:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
    }


def _set_session_cookies(response: Response, token: str, csrf: str) -> None:
    max_age = SESSION_TTL_HOURS * 60 * 60
    response.set_cookie(
        SESSION_COOKIE_NAME,
        token,
        max_age=max_age,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )
    response.set_cookie(
        CSRF_COOKIE_NAME,
        csrf,
        max_age=max_age,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )


@router.post("/login")
def login(
    payload: LoginInput,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None:
        verify_dummy_password(payload.password)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    now = utc_now()
    db.execute(delete(UserSession).where(UserSession.expires_at <= now))
    token = new_secret()
    csrf = new_secret()
    session = UserSession(
        user_id=user.id,
        token_hash=token_digest(token),
        csrf_token_hash=token_digest(csrf),
        expires_at=now + timedelta(hours=SESSION_TTL_HOURS),
        last_seen_at=now,
    )
    db.add(session)
    record_event(
        db,
        actor_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    _set_session_cookies(response, token, csrf)
    return {"user": public_user(user), "session_expires_at": session.expires_at.isoformat()}


@router.get("/me")
def me(auth: AuthContext = Depends(get_current_auth)) -> dict[str, object]:
    return {"user": public_user(auth.user)}


@router.post("/logout")
def logout(
    response: Response,
    auth: AuthContext = Depends(get_current_auth),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    del csrf_auth
    record_event(
        db,
        actor_id=auth.user.id,
        action="auth.logout",
        resource_type="user",
        resource_id=auth.user.id,
    )
    db.delete(auth.session)
    db.commit()
    response.delete_cookie(SESSION_COOKIE_NAME, path="/", secure=COOKIE_SECURE, httponly=True, samesite="strict")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", secure=COOKIE_SECURE, httponly=False, samesite="strict")
    return {"signed_out": True}


@router.post("/password")
def change_password(
    payload: PasswordChangeInput,
    auth: AuthContext = Depends(get_current_auth),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    del csrf_auth
    if not verify_password(payload.current_password, auth.user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a different password")

    auth.user.password_hash = hash_password(payload.new_password)
    auth.user.must_change_password = False
    auth.user.updated_at = utc_now()
    db.execute(
        delete(UserSession).where(
            UserSession.user_id == auth.user.id,
            UserSession.id != auth.session.id,
        )
    )
    record_event(
        db,
        actor_id=auth.user.id,
        action="auth.password_changed",
        resource_type="user",
        resource_id=auth.user.id,
    )
    db.commit()
    return {"password_changed": True, "user": public_user(auth.user)}
