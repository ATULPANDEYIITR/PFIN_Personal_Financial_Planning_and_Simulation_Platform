"""Administrator-only named user provisioning and role management."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .audit import record_event
from .database import get_db
from .dependencies import AuthContext, require_csrf, require_roles
from .models import User, UserSession, utc_now
from .schemas import UserCreateInput, UserPasswordResetInput, UserUpdateInput
from .security import hash_password


router = APIRouter(prefix="/users", tags=["user administration"])


def _serialize_user(user: User) -> dict[str, object]:
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
        "created_at": user.created_at.isoformat(),
        "updated_at": user.updated_at.isoformat(),
    }


@router.get("")
def list_users(
    auth: AuthContext = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    del auth
    users = db.scalars(select(User).order_by(User.display_name.asc(), User.email.asc())).all()
    return {"items": [_serialize_user(user) for user in users], "total": len(users)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateInput,
    auth: AuthContext = Depends(require_roles("admin")),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    del csrf_auth
    if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(
        email=payload.email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        must_change_password=True,
    )
    db.add(user)
    db.flush()
    record_event(
        db,
        actor_id=auth.user.id,
        action="user.created",
        resource_type="user",
        resource_id=user.id,
        details={"role": user.role},
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.patch("/{user_id}")
def update_user(
    user_id: UUID,
    payload: UserUpdateInput,
    auth: AuthContext = Depends(require_roles("admin")),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    del csrf_auth
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least one field to update")

    next_role = changes.get("role", user.role)
    next_active = changes.get("is_active", user.is_active)
    if user.role == "admin" and user.is_active and (next_role != "admin" or next_active is False):
        active_admins = db.scalar(
            select(func.count()).select_from(User).where(User.role == "admin", User.is_active.is_(True))
        )
        if active_admins is not None and active_admins <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The last active administrator cannot be demoted or deactivated",
            )

    for field in ("display_name", "role", "is_active"):
        if field in changes:
            if changes[field] is None:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=field + " cannot be null")
            setattr(user, field, changes[field])

    user.updated_at = utc_now()
    if "role" in changes or changes.get("is_active") is False:
        db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    record_event(
        db,
        actor_id=auth.user.id,
        action="user.updated",
        resource_type="user",
        resource_id=user.id,
        details={"changed_fields": sorted(changes.keys())},
    )
    db.commit()
    db.refresh(user)
    return _serialize_user(user)


@router.post("/{user_id}/reset-password")
def reset_password(
    user_id: UUID,
    payload: UserPasswordResetInput,
    auth: AuthContext = Depends(require_roles("admin")),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    del csrf_auth
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.password_hash = hash_password(payload.temporary_password)
    user.must_change_password = True
    user.updated_at = utc_now()
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    record_event(
        db,
        actor_id=auth.user.id,
        action="user.password_reset",
        resource_type="user",
        resource_id=user.id,
    )
    db.commit()
    return {"password_reset": True, "must_change_password": True}
