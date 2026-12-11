"""Append-only audit trail. Written in the same transaction as the change it records."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.platform import AuditEvent


def _jsonable(value: Any) -> Any:
    if isinstance(value, (uuid.UUID, datetime, date)):
        return str(value)
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    return value


def diff_fields(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    changes = {}
    for key in after:
        b, a = _jsonable(before.get(key)), _jsonable(after.get(key))
        if isinstance(b, (int, float)) and isinstance(a, (int, float)) and float(a) == float(b):
            continue
        if b != a:
            changes[key] = {"from": b, "to": a}
    return changes


def record_audit(db: Session, principal, action: str, entity_type: str, entity_id: Any,
                 workspace_id: Optional[uuid.UUID], changes: Optional[Dict[str, Any]] = None,
                 request_id: Optional[str] = None) -> AuditEvent:
    event = AuditEvent(
        workspace_id=workspace_id,
        actor_id=None if principal is None or principal.is_dev else principal.user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        changes=_jsonable(changes or {}),
        request_id=request_id,
    )
    db.add(event)
    return event
