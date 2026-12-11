"""Load-and-authorise helpers shared by plan and workforce routes."""

import uuid

from sqlalchemy.orm import Session

from app.core.auth import Principal
from app.core.errors import NotFoundError
from app.models.expansion_plan import ExpansionPlan
from app.models.workforce import WorkforceRequirement


def plan_for(db: Session, principal: Principal, plan_id: uuid.UUID, min_role: str = "viewer") -> ExpansionPlan:
    plan = db.get(ExpansionPlan, plan_id)
    if plan is None:
        raise NotFoundError("Expansion plan not found.")
    principal.require(plan.workspace_id, min_role)
    return plan


def workforce_for(db: Session, principal: Principal, workforce_id: uuid.UUID,
                  min_role: str = "viewer") -> WorkforceRequirement:
    item = db.get(WorkforceRequirement, workforce_id)
    if item is None:
        raise NotFoundError("Workforce requirement not found.")
    plan_for(db, principal, item.plan_id, min_role)
    return item
