"""Company CRUD, scoped to the caller's workspaces."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_principal
from app.db.session import get_db
from app.schemas.company import CompanyCreate, CompanyResponse, CompanyUpdate
from app.services.company_service import CompanyService

router = APIRouter(prefix="/companies", tags=["Companies"])


def _rid(request: Request):
    return getattr(request.state, "request_id", None)


@router.post("", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED, summary="Create company")
def create_company(data: CompanyCreate, request: Request, db: Session = Depends(get_db),
                   principal: Principal = Depends(get_principal)) -> CompanyResponse:
    return CompanyResponse.model_validate(CompanyService.create(db, principal, data, _rid(request)))


@router.get("", response_model=List[CompanyResponse], summary="List companies")
def list_companies(skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                   db: Session = Depends(get_db), principal: Principal = Depends(get_principal)) -> List[CompanyResponse]:
    return [CompanyResponse.model_validate(c) for c in CompanyService.list_for(db, principal, skip, limit)]


@router.get("/{company_id}", response_model=CompanyResponse, summary="Get company")
def get_company(company_id: uuid.UUID, db: Session = Depends(get_db),
                principal: Principal = Depends(get_principal)) -> CompanyResponse:
    return CompanyResponse.model_validate(CompanyService.get_for(db, principal, company_id))


@router.patch("/{company_id}", response_model=CompanyResponse, summary="Update company")
def update_company(company_id: uuid.UUID, data: CompanyUpdate, request: Request, db: Session = Depends(get_db),
                   principal: Principal = Depends(get_principal)) -> CompanyResponse:
    company = CompanyService.get_for(db, principal, company_id, "analyst")
    return CompanyResponse.model_validate(CompanyService.update(db, principal, company, data, _rid(request)))


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete company and its plans")
def delete_company(company_id: uuid.UUID, request: Request, db: Session = Depends(get_db),
                   principal: Principal = Depends(get_principal)) -> Response:
    company = CompanyService.get_for(db, principal, company_id, "admin")
    CompanyService.delete(db, principal, company, _rid(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
