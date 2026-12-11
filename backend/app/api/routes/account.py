"""Current user, workspace membership management, notifications and audit trail."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_principal
from app.core.errors import AppError, NotFoundError
from app.db.session import get_db
from app.models.platform import AuditEvent, Notification, Workspace, WorkspaceMember
from app.schemas.account import (
    AuditEventResponse,
    MemberResponse,
    MemberUpsert,
    MeResponse,
    NotificationResponse,
    WorkspaceMembership,
)
from app.services.audit_service import record_audit

router = APIRouter(tags=["Account"])


@router.get("/me", response_model=MeResponse, summary="Signed-in user and workspaces")
def me(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> MeResponse:
    names = {}
    if principal.roles:
        names = {w.id: w.name for w in db.scalars(select(Workspace).where(Workspace.id.in_(principal.workspace_ids)))}
    return MeResponse(
        user_id=principal.user_id,
        email=principal.email,
        auth_mode="development" if principal.is_dev else "supabase",
        active_workspace_id=principal.active_workspace_id,
        workspaces=[WorkspaceMembership(workspace_id=ws, name=names.get(ws, ""), role=role)
                    for ws, role in principal.roles.items()],
    )


# ----------------------------------------------------------------------------- members
def _active_ws(principal: Principal, min_role: str) -> uuid.UUID:
    if principal.is_dev:
        raise AppError("Workspace membership is not available in development mode (auth disabled).", 400, "auth_disabled")
    ws = principal.require_active_workspace(min_role)
    assert ws is not None
    return ws


@router.get("/workspace/members", response_model=List[MemberResponse], summary="Members of the active workspace")
def list_members(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> List[MemberResponse]:
    ws = _active_ws(principal, "viewer")
    rows = db.scalars(select(WorkspaceMember).where(WorkspaceMember.workspace_id == ws)).all()
    emails = _emails(db, [r.user_id for r in rows])
    return [MemberResponse(user_id=r.user_id, email=emails.get(r.user_id), role=r.role, created_at=r.created_at) for r in rows]


def _emails(db: Session, ids: List[uuid.UUID]) -> dict:
    if not ids or db.bind.dialect.name != "postgresql":
        return {}
    rows = db.execute(text("select id, email from auth.users where id = any(:ids)"), {"ids": ids}).all()
    return {r[0]: r[1] for r in rows}


@router.put("/workspace/members", response_model=MemberResponse, summary="Add a member or change their role")
def upsert_member(body: MemberUpsert, principal: Principal = Depends(get_principal),
                  db: Session = Depends(get_db)) -> MemberResponse:
    ws = _active_ws(principal, "admin")
    if db.bind.dialect.name != "postgresql":
        raise AppError("Member management requires the Supabase database.", 400, "unsupported")
    user_id = db.execute(text("select id from auth.users where lower(email) = lower(:e)"), {"e": body.email}).scalar()
    if user_id is None:
        raise NotFoundError("No ARGUS account uses that e-mail. Ask them to sign up first.")
    member = db.get(WorkspaceMember, {"workspace_id": ws, "user_id": user_id})
    if member is not None and member.role == "owner":
        raise AppError("The owner's role cannot be changed here.", 409, "owner_immutable")
    before = member.role if member else None
    if member is None:
        member = WorkspaceMember(workspace_id=ws, user_id=user_id, role=body.role, invited_by=principal.user_id)
        db.add(member)
    else:
        member.role = body.role
    record_audit(db, principal, "member.upserted", "workspace_member", user_id, ws, {"role": {"from": before, "to": body.role}})
    db.commit()
    db.refresh(member)
    return MemberResponse(user_id=member.user_id, email=body.email, role=member.role, created_at=member.created_at)


@router.delete("/workspace/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a member")
def remove_member(user_id: uuid.UUID, principal: Principal = Depends(get_principal),
                  db: Session = Depends(get_db)) -> Response:
    ws = _active_ws(principal, "admin")
    member = db.get(WorkspaceMember, {"workspace_id": ws, "user_id": user_id})
    if member is None:
        raise NotFoundError("Member not found.")
    if member.role == "owner":
        raise AppError("The workspace owner cannot be removed.", 409, "owner_immutable")
    record_audit(db, principal, "member.removed", "workspace_member", user_id, ws, {"role": {"from": member.role, "to": None}})
    db.delete(member)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------- notifications
@router.get("/notifications", response_model=List[NotificationResponse], summary="My notifications")
def list_notifications(limit: int = Query(50, ge=1, le=200), unread_only: bool = False,
                       principal: Principal = Depends(get_principal),
                       db: Session = Depends(get_db)) -> List[NotificationResponse]:
    stmt = select(Notification).where(Notification.user_id == principal.user_id)
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    rows = db.scalars(stmt.order_by(Notification.created_at.desc()).limit(limit)).all()
    return [NotificationResponse.model_validate(r, from_attributes=True) for r in rows]


@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(notification_id: uuid.UUID, principal: Principal = Depends(get_principal),
              db: Session = Depends(get_db)) -> Response:
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != principal.user_id:
        raise NotFoundError("Notification not found.")
    if n.read_at is None:
        n.read_at = datetime.now(timezone.utc)
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/notifications/read-all", status_code=status.HTTP_204_NO_CONTENT)
def mark_all_read(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> Response:
    db.execute(update(Notification).where(Notification.user_id == principal.user_id, Notification.read_at.is_(None))
               .values(read_at=datetime.now(timezone.utc)))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------- audit
@router.get("/audit", response_model=List[AuditEventResponse], summary="Audit trail")
def list_audit(entity_type: Optional[str] = None, entity_id: Optional[str] = None,
               limit: int = Query(100, ge=1, le=500),
               principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> List[AuditEventResponse]:
    stmt = select(AuditEvent)
    if not principal.is_dev:
        ws = principal.require_active_workspace("viewer")
        # Plan history is visible to all members; the full workspace log needs admin.
        if entity_type is None or entity_id is None:
            principal.require(ws, "admin")
        stmt = stmt.where(AuditEvent.workspace_id == ws)
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditEvent.entity_id == entity_id)
    rows = db.scalars(stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit)).all()
    return [AuditEventResponse.model_validate(r, from_attributes=True) for r in rows]
