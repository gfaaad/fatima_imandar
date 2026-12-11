"""
API routes for direct WorkforceRequirement modifications (PATCH and DELETE).
"""

import uuid
from fastapi import APIRouter, Depends, status, Response
from sqlalchemy.orm import Session
from app.core.auth import Principal, get_principal
from app.db.session import get_db
from app.services.access import workforce_for
from app.schemas.workforce import (
    WorkforceRequirementUpdate,
    WorkforceRequirementResponse,
)
from app.services.workforce_service import WorkforceService

router = APIRouter(prefix="/workforce", tags=["Workforce Requirements"])


@router.patch(
    "/{workforce_id}",
    response_model=WorkforceRequirementResponse,
    summary="Update Workforce Requirement",
    description="Partially updates an existing workforce role requirement record.",
)
def update_workforce(
    workforce_id: uuid.UUID,
    data: WorkforceRequirementUpdate,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> WorkforceRequirementResponse:
    workforce = workforce_for(db, principal, workforce_id, "analyst")
    updated = WorkforceService.update(db=db, workforce=workforce, data=data)
    return WorkforceRequirementResponse.model_validate(updated)


@router.delete(
    "/{workforce_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Workforce Requirement",
    description="Deletes a workforce role requirement by UUID.",
)
def delete_workforce(
    workforce_id: uuid.UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_principal),
) -> Response:
    workforce = workforce_for(db, principal, workforce_id, "analyst")
    WorkforceService.delete(db=db, workforce=workforce)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
