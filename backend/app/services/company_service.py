"""
Service layer for Company business logic and database transactions.
"""

from typing import List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.company import Company
from app.schemas.company import CompanyCreate, CompanyUpdate


class CompanyService:
    @staticmethod
    def get_by_id(db: Session, company_id: uuid.UUID) -> Optional[Company]:
        stmt = select(Company).where(Company.id == company_id)
        return db.scalars(stmt).first()

    @staticmethod
    def list_all(db: Session, skip: int = 0, limit: int = 100) -> List[Company]:
        stmt = select(Company).order_by(Company.created_at.desc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def create(db: Session, data: CompanyCreate) -> Company:
        company_id = data.id or uuid.uuid4()
        hq = data.headquarters_country or data.current_country or "India"
        scale = data.business_scale or data.company_size or "11-50 employees"

        company = Company(
            id=company_id,
            name=data.name,
            headquarters_country=hq,
            industry=data.industry,
            business_scale=scale,
            expansion_objective=data.expansion_objective,
        )
        db.add(company)
        db.commit()
        db.refresh(company)
        return company

    @staticmethod
    def update(db: Session, company: Company, data: CompanyUpdate) -> Company:
        update_data = data.model_dump(exclude_unset=True)
        if "name" in update_data and update_data["name"] is not None:
            company.name = update_data["name"]
        if "headquarters_country" in update_data or "current_country" in update_data:
            company.headquarters_country = update_data.get("headquarters_country") or update_data.get("current_country")
        if "industry" in update_data and update_data["industry"] is not None:
            company.industry = update_data["industry"]
        if "business_scale" in update_data or "company_size" in update_data:
            company.business_scale = update_data.get("business_scale") or update_data.get("company_size")
        if "expansion_objective" in update_data:
            company.expansion_objective = update_data["expansion_objective"]

        db.add(company)
        db.commit()
        db.refresh(company)
        return company

    @staticmethod
    def delete(db: Session, company: Company) -> None:
        db.delete(company)
        db.commit()
