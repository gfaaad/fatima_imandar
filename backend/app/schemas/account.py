import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class WorkspaceMembership(BaseModel):
    workspace_id: uuid.UUID
    name: str
    role: Literal["owner", "admin", "analyst", "viewer"]


class MeResponse(BaseModel):
    user_id: uuid.UUID
    email: Optional[str]
    auth_mode: Literal["supabase", "development"]
    active_workspace_id: Optional[uuid.UUID]
    workspaces: List[WorkspaceMembership]


class MemberResponse(BaseModel):
    user_id: uuid.UUID
    email: Optional[str] = None
    role: str
    created_at: datetime


class MemberUpsert(BaseModel):
    email: str = Field(..., min_length=3, max_length=320)
    role: Literal["admin", "analyst", "viewer"]


class NotificationResponse(BaseModel):
    id: uuid.UUID
    title: str
    message: str
    category: str
    severity: str
    link: Optional[str]
    created_at: datetime
    read_at: Optional[datetime]


class AuditEventResponse(BaseModel):
    id: int
    action: str
    entity_type: str
    entity_id: Optional[str]
    actor_id: Optional[uuid.UUID]
    changes: dict
    created_at: datetime
