"""
API routes for Company profile CRUD operations.
"""

from typing import List
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.schemas.company import CompanyCreate, CompanyResponse
from app.services.company_service import CompanyService

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Company",
    description="Registers a new company or startup profile in the database.",
)
def create_company(
    data: CompanyCreate,
    db: Session = Depends(get_db),
) -> CompanyResponse:
    company = CompanyService.create(db=db, data=data)
    return CompanyResponse.model_validate(company)


@router.get(
    "",
    response_model=List[CompanyResponse],
    summary="List Companies",
    description="Retrieves a paginated list of registered companies.",
)
def list_companies(
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(100, ge=1, le=500, description="Max records to return"),
    db: Session = Depends(get_db),
) -> List[CompanyResponse]:
    companies = CompanyService.list_all(db=db, skip=skip, limit=limit)
    return [CompanyResponse.model_validate(c) for c in companies]


@router.get(
    "/{company_id}",
    response_model=CompanyResponse,
    summary="Get Company by ID",
    description="Retrieves full profile details for a specific company by UUID.",
)
def get_company(
    company_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CompanyResponse:
    company = CompanyService.get_by_id(db=db, company_id=company_id)
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company with ID '{company_id}' was not found.",
        )
    return CompanyResponse.model_validate(company)
