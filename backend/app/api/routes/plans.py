"""
API routes for ExpansionPlan CRUD operations and nested workforce requirements.
"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status, Response
from sqlalchemy.orm import Session
from app.db.session import get_db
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
) -> ExpansionPlanResponse:
    plan = PlanService.create(db=db, data=data)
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
) -> List[ExpansionPlanResponse]:
    plans = PlanService.list_all(db=db, company_id=company_id, skip=skip, limit=limit)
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
) -> ExpansionPlanDetailResponse:
    plan = PlanService.get_by_id(db=db, plan_id=plan_id, load_relations=True)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expansion plan with ID '{plan_id}' was not found.",
        )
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
) -> ExpansionPlanResponse:
    plan = PlanService.get_by_id(db=db, plan_id=plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expansion plan with ID '{plan_id}' was not found.",
        )
    updated = PlanService.update(db=db, plan=plan, data=data)
    return ExpansionPlanResponse.model_validate(updated)


@router.delete(
    "/{plan_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Expansion Plan",
    description="Deletes an expansion plan and cascades deletion to all attached workforce requirements.",
)
def delete_plan(
    plan_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> Response:
    plan = PlanService.get_by_id(db=db, plan_id=plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expansion plan with ID '{plan_id}' was not found.",
        )
    PlanService.delete(db=db, plan=plan)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
) -> List[WorkforceRequirementResponse]:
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
) -> WorkforceRequirementResponse:
    item = WorkforceService.create_for_plan(db=db, plan_id=plan_id, data=data)
    return WorkforceRequirementResponse.model_validate(item)
