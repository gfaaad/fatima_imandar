"""Company persistence, scoped to the caller's workspaces."""

import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal
from app.core.errors import NotFoundError
from app.models.company import Company
from app.schemas.company import CompanyCreate, CompanyUpdate
from app.services.audit_service import record_audit, diff_fields

_FIELDS = ("name", "headquarters_country", "industry", "business_scale", "expansion_objective",
           "business_model", "annual_revenue_usd", "employee_count", "website")


def scoped_companies(principal: Principal):
    stmt = select(Company)
    if not principal.is_dev:
        stmt = stmt.where(Company.workspace_id.in_(principal.workspace_ids or [uuid.UUID(int=0)]))
    return stmt


class CompanyService:
    @staticmethod
    def get_for(db: Session, principal: Principal, company_id: uuid.UUID, min_role: str = "viewer") -> Company:
        company = db.get(Company, company_id)
        if company is None:
            raise NotFoundError("Company not found.")
        principal.require(company.workspace_id, min_role)
        return company

    @staticmethod
    def list_for(db: Session, principal: Principal, skip: int = 0, limit: int = 100) -> List[Company]:
        stmt = scoped_companies(principal).order_by(Company.created_at.desc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def create(db: Session, principal: Principal, data: CompanyCreate, request_id: Optional[str] = None) -> Company:
        workspace_id = principal.require_active_workspace("analyst")
        company = Company(
            id=data.id or uuid.uuid4(),
            workspace_id=workspace_id,
            created_by=None if principal.is_dev else principal.user_id,
            **{f: getattr(data, f) for f in _FIELDS},
        )
        db.add(company)
        db.flush()
        record_audit(db, principal, "company.created", "company", company.id, workspace_id,
                     {f: {"from": None, "to": getattr(company, f)} for f in _FIELDS if getattr(company, f) is not None},
                     request_id)
        db.commit()
        db.refresh(company)
        return company

    @staticmethod
    def update(db: Session, principal: Principal, company: Company, data: CompanyUpdate,
               request_id: Optional[str] = None) -> Company:
        principal.require(company.workspace_id, "analyst")
        updates = data.model_dump(exclude_unset=True)
        before = {f: getattr(company, f) for f in _FIELDS}
        for f in _FIELDS:
            if f in updates and not (f in ("name", "headquarters_country", "industry") and updates[f] is None):
                setattr(company, f, updates[f])
        changes = diff_fields(before, {f: getattr(company, f) for f in _FIELDS})
        if changes:
            record_audit(db, principal, "company.updated", "company", company.id, company.workspace_id, changes, request_id)
        db.commit()
        db.refresh(company)
        return company

    @staticmethod
    def delete(db: Session, principal: Principal, company: Company, request_id: Optional[str] = None) -> None:
        principal.require(company.workspace_id, "admin")
        record_audit(db, principal, "company.deleted", "company", company.id, company.workspace_id,
                     {"name": {"from": company.name, "to": None}}, request_id)
        db.delete(company)
        db.commit()
