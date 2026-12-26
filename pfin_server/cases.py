"""PostgreSQL-backed investigation case APIs and access controls."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from .audit import record_event
from .database import get_db
from .dependencies import AuthContext, get_signed_in_auth, require_csrf
from .models import AuditEvent, InvestigationCase, User, utc_now
from .schemas import CaseCreateInput, CaseUpdateInput


router = APIRouter(prefix="/cases", tags=["investigation cases"])


def _can_read(user: User, case: InvestigationCase) -> bool:
    if user.role in {"admin", "viewer"}:
        return True
    return case.created_by == user.id or case.assigned_to == user.id


def _can_edit(user: User, case: InvestigationCase) -> bool:
    if user.role == "admin":
        return True
    return user.role == "investigator" and (
        case.created_by == user.id or case.assigned_to == user.id
    )


def _case_or_404(db: Session, user: User, case_id: UUID) -> InvestigationCase:
    case = db.get(InvestigationCase, case_id)
    if case is None or not _can_read(user, case):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def _assignable_user(db: Session, assigned_to: UUID | None) -> User | None:
    if assigned_to is None:
        return None
    user = db.get(User, assigned_to)
    if user is None or not user.is_active or user.role not in {"admin", "investigator"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cases can only be assigned to active administrators or investigators",
        )
    return user


def _serialize_case(db: Session, case: InvestigationCase) -> dict[str, object]:
    assigned = db.get(User, case.assigned_to) if case.assigned_to else None
    creator = db.get(User, case.created_by)
    updater = db.get(User, case.updated_by) if case.updated_by else None
    return {
        "id": str(case.id),
        "case_number": case.case_number,
        "title": case.title,
        "summary": case.summary,
        "description": case.description,
        "status": case.status,
        "priority": case.priority,
        "assigned_to": str(case.assigned_to) if case.assigned_to else None,
        "assigned_to_name": assigned.display_name if assigned else None,
        "created_by": str(case.created_by),
        "created_by_name": creator.display_name if creator else None,
        "updated_by": str(case.updated_by) if case.updated_by else None,
        "updated_by_name": updater.display_name if updater else None,
        "version": case.version,
        "created_at": case.created_at.isoformat(),
        "updated_at": case.updated_at.isoformat(),
        "closed_at": case.closed_at.isoformat() if case.closed_at else None,
    }


def _case_number() -> str:
    return "INV-" + datetime.now(UTC).strftime("%Y%m%d") + "-" + secrets.token_hex(3).upper()


@router.get("")
def list_cases(
    q: str | None = Query(default=None, max_length=100),
    case_status: Literal["open", "in_progress", "on_hold", "closed"] | None = Query(default=None, alias="status"),
    priority: Literal["low", "normal", "high", "critical"] | None = None,
    assigned_to: UUID | None = None,
    page: int = Query(default=1, ge=1, le=100000),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: str = Query(default="updated_at"),
    sort_order: Literal["asc", "desc"] = "desc",
    auth: AuthContext = Depends(get_signed_in_auth),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    query = select(InvestigationCase)
    if auth.user.role == "investigator":
        query = query.where(
            or_(
                InvestigationCase.created_by == auth.user.id,
                InvestigationCase.assigned_to == auth.user.id,
            )
        )
    if case_status:
        query = query.where(InvestigationCase.status == case_status)
    if priority:
        query = query.where(InvestigationCase.priority == priority)
    if assigned_to:
        query = query.where(InvestigationCase.assigned_to == assigned_to)
    if q:
        term = "%" + q.strip() + "%"
        query = query.where(
            or_(
                InvestigationCase.case_number.ilike(term),
                InvestigationCase.title.ilike(term),
                InvestigationCase.summary.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    sort_fields = {
        "created_at": InvestigationCase.created_at,
        "updated_at": InvestigationCase.updated_at,
        "priority": InvestigationCase.priority,
        "status": InvestigationCase.status,
        "case_number": InvestigationCase.case_number,
    }
    if sort_by not in sort_fields:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported sort field")
    sort_column = sort_fields[sort_by]
    ordering = sort_column.asc() if sort_order == "asc" else desc(sort_column)
    cases = db.scalars(
        query.order_by(ordering, InvestigationCase.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [_serialize_case(db, case) for case in cases],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_case(
    payload: CaseCreateInput,
    auth: AuthContext = Depends(get_signed_in_auth),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    del csrf_auth
    if auth.user.role not in {"admin", "investigator"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot create cases")
    if auth.user.role == "investigator" and payload.assigned_to not in {None, auth.user.id}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Investigators may assign new cases only to themselves")

    assigned_to = payload.assigned_to
    if auth.user.role == "investigator":
        assigned_to = auth.user.id
    _assignable_user(db, assigned_to)

    case = InvestigationCase(
        case_number=_case_number(),
        title=payload.title,
        summary=payload.summary,
        description=payload.description,
        status=payload.status,
        priority=payload.priority,
        assigned_to=assigned_to,
        created_by=auth.user.id,
        updated_by=auth.user.id,
    )
    if case.status == "closed":
        case.closed_at = utc_now()
    db.add(case)
    db.flush()
    record_event(
        db,
        actor_id=auth.user.id,
        action="case.created",
        resource_type="investigation_case",
        resource_id=case.id,
        details={"case_number": case.case_number},
    )
    db.commit()
    db.refresh(case)
    return _serialize_case(db, case)


@router.get("/{case_id}")
def get_case(
    case_id: UUID,
    auth: AuthContext = Depends(get_signed_in_auth),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    case = _case_or_404(db, auth.user, case_id)
    return _serialize_case(db, case)


@router.patch("/{case_id}")
def update_case(
    case_id: UUID,
    payload: CaseUpdateInput,
    auth: AuthContext = Depends(get_signed_in_auth),
    csrf_auth: AuthContext = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    del csrf_auth
    case = _case_or_404(db, auth.user, case_id)
    if not _can_edit(auth.user, case):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot update this case")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Provide at least one field to update")
    for field in ("title", "summary", "description", "status", "priority"):
        if field in changes:
            if changes[field] is None:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=field + " cannot be null")
            setattr(case, field, changes[field])

    if "assigned_to" in changes:
        if auth.user.role != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only administrators may reassign cases")
        _assignable_user(db, changes["assigned_to"])
        case.assigned_to = changes["assigned_to"]

    case.closed_at = utc_now() if case.status == "closed" else None
    case.updated_by = auth.user.id
    case.updated_at = utc_now()
    case.version += 1
    record_event(
        db,
        actor_id=auth.user.id,
        action="case.updated",
        resource_type="investigation_case",
        resource_id=case.id,
        details={"changed_fields": sorted(changes.keys()), "version": case.version},
    )
    db.commit()
    db.refresh(case)
    return _serialize_case(db, case)


@router.get("/{case_id}/events")
def list_case_events(
    case_id: UUID,
    auth: AuthContext = Depends(get_signed_in_auth),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    case = _case_or_404(db, auth.user, case_id)
    events = db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.resource_type == "investigation_case",
            AuditEvent.resource_id == case.id,
        )
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(100)
    ).all()
    items: list[dict[str, object]] = []
    for event in events:
        actor = db.get(User, event.actor_id) if event.actor_id else None
        items.append({
            "id": str(event.id),
            "action": event.action,
            "actor_name": actor.display_name if actor else "Former user",
            "details": event.details,
            "created_at": event.created_at.isoformat(),
        })
    return {"items": items, "total": len(items)}
