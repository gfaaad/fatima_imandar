"""
API routes for ExpansionPlan CRUD operations and nested workforce requirements.
"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session
from app.core.auth import Principal, get_principal
from app.db.session import get_db
from app.services.access import plan_for
from app.services.audit_service import record_audit
from app.schemas.expansion_plan import (
    ExpansionPlanCreate,
    ExpansionPlanUpdate,
    ExpansionPlanResponse,
    ExpansionPlanDetailResponse,
)
from app.schemas.workforce import (
    WorkforceRequirementCreate,
    WorkforceRequirementResponse,
)
from app.services.plan_service import PlanService
from app.schemas.plan_snapshot import PlanSnapshot, PlanSnapshotResponse
from app.schemas.plan_progress import PlanProgressResponse
from app.services.workforce_service import WorkforceService

router = APIRouter(prefix="/plans", tags=["Expansion Plans"])


@router.post(
    "",
    response_model=ExpansionPlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Expansion Plan",
    description="Creates a new expansion plan for a verified parent company.",
)
def create_plan(
    data: ExpansionPlanCreate,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> ExpansionPlanResponse:
    plan = PlanService.create(db=db, data=data, principal=principal)
    return ExpansionPlanResponse.model_validate(plan)


@router.get(
    "",
    response_model=List[ExpansionPlanResponse],
    summary="List Expansion Plans",
    description="Retrieves expansion plans with optional filtering by parent company_id.",
)
def list_plans(
    company_id: Optional[uuid.UUID] = Query(None, description="Filter plans by company ID"),
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Max records to return"),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> List[ExpansionPlanResponse]:
    plans = PlanService.list_all(db=db, company_id=company_id, skip=skip, limit=limit, principal=principal)
    return [ExpansionPlanResponse.model_validate(p) for p in plans]


@router.get(
    "/{plan_id}",
    response_model=ExpansionPlanDetailResponse,
    summary="Get Expansion Plan by ID",
    description="Retrieves an expansion plan by UUID, including all attached workforce requirements.",
)
def get_plan(
    plan_id: uuid.UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> ExpansionPlanDetailResponse:
    plan_for(db, principal, plan_id, "viewer")
    plan = PlanService.get_by_id(db=db, plan_id=plan_id, load_relations=True)
    return ExpansionPlanDetailResponse.model_validate(plan)


@router.patch(
    "/{plan_id}",
    response_model=ExpansionPlanResponse,
    summary="Update Expansion Plan",
    description="Partially updates fields of an existing expansion plan.",
)
def update_plan(
    plan_id: uuid.UUID,
    data: ExpansionPlanUpdate,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> ExpansionPlanResponse:
    plan = plan_for(db, principal, plan_id, "analyst")
    updated = PlanService.update(db=db, plan=plan, data=data, principal=principal)
    return ExpansionPlanResponse.model_validate(updated)


@router.put(
    "/{plan_id}/snapshot",
    response_model=PlanSnapshotResponse,
    summary="Create or replace a full plan (idempotent)",
    description=(
        "Writes company, plan and the complete workforce set in one transaction. "
        "The client supplies the plan UUID, so retries never create duplicates."
    ),
)
def put_plan_snapshot(
    plan_id: uuid.UUID,
    data: PlanSnapshot,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> PlanSnapshotResponse:
    plan, created = PlanService.upsert_snapshot(
        db=db, plan_id=plan_id, snap=data, principal=principal,
        request_id=getattr(request.state, "request_id", None),
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return PlanSnapshotResponse(created=created, plan=ExpansionPlanDetailResponse.model_validate(plan))


@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Expansion Plan",
    description="Deletes an expansion plan and cascades deletion to all attached workforce requirements.",
)
def delete_plan(
    plan_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> Response:
    plan = plan_for(db, principal, plan_id, "admin")
    record_audit(db, principal, "plan.deleted", "expansion_plan", plan.id, plan.workspace_id,
                 {"title": {"from": plan.title, "to": None}}, getattr(request.state, "request_id", None))
    PlanService.delete(db=db, plan=plan)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{plan_id}/progress",
    response_model=PlanProgressResponse,
    summary="Saved work for the guided workflow",
    description=(
        "Counts the artifacts saved against this plan (workforce roles, uploaded and "
        "reviewed documents, risk assessments, simulation runs, generated reports). "
        "The frontend derives workflow step completion from these counts."
    ),
)
def get_plan_progress(
    plan_id: uuid.UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> PlanProgressResponse:
    from sqlalchemy import func, select
    from app.models.platform import Report, RiskAssessment, SimulationRun, UploadedDocument
    from app.models.workforce import WorkforceRequirement

    plan_for(db, principal, plan_id, "viewer")

    def count(model, *extra):
        return db.scalar(select(func.count()).select_from(model).where(model.plan_id == plan_id, *extra)) or 0

    def latest(model):
        return db.scalar(select(func.max(model.created_at)).where(model.plan_id == plan_id))

    stamps = [t for t in (latest(UploadedDocument), latest(RiskAssessment),
                          latest(SimulationRun), latest(Report)) if t is not None]
    return PlanProgressResponse(
        plan_id=str(plan_id),
        workforce_roles=count(WorkforceRequirement),
        documents_uploaded=count(UploadedDocument),
        documents_reviewed=count(UploadedDocument, UploadedDocument.reviewed_at.is_not(None)),
        risk_assessments=count(RiskAssessment),
        simulation_runs=count(SimulationRun),
        reports=count(Report),
        last_activity_at=max(stamps) if stamps else None,
    )


# ------------------------------------------------------------------------------
# Nested Workforce Requirements endpoints under /plans/{plan_id}/workforce
# ------------------------------------------------------------------------------

@router.get(
    "/{plan_id}/workforce",
    response_model=List[WorkforceRequirementResponse],
    summary="List Workforce Requirements for Plan",
    description="Retrieves all role staffing requirements configured for a specific expansion plan.",
)
def list_plan_workforce(
    plan_id: uuid.UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> List[WorkforceRequirementResponse]:
    plan_for(db, principal, plan_id, "viewer")
    workforce_items = WorkforceService.list_by_plan(db=db, plan_id=plan_id)
    return [WorkforceRequirementResponse.model_validate(w) for w in workforce_items]


@router.post(
    "/{plan_id}/workforce",
    response_model=WorkforceRequirementResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add Workforce Requirement to Plan",
    description="Creates a new workforce requirement associated with the specified expansion plan.",
)
def add_plan_workforce(
    plan_id: uuid.UUID,
    data: WorkforceRequirementCreate,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> WorkforceRequirementResponse:
    plan_for(db, principal, plan_id, "analyst")
    item = WorkforceService.create_for_plan(db=db, plan_id=plan_id, data=data)
    return WorkforceRequirementResponse.model_validate(item)
