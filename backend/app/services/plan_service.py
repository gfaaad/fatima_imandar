"""
Service layer for ExpansionPlan business logic and database transactions.
"""

from typing import List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models.company import Company
from app.models.expansion_plan import ExpansionPlan
from app.schemas.expansion_plan import ExpansionPlanCreate, ExpansionPlanUpdate


class PlanService:
    @staticmethod
    def get_by_id(db: Session, plan_id: uuid.UUID, load_relations: bool = False) -> Optional[ExpansionPlan]:
        stmt = select(ExpansionPlan).where(ExpansionPlan.id == plan_id)
        if load_relations:
            stmt = stmt.options(
                selectinload(ExpansionPlan.workforce),
                selectinload(ExpansionPlan.company),
            )
        return db.scalars(stmt).first()

    @staticmethod
    def list_all(
        db: Session,
        company_id: Optional[uuid.UUID] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[ExpansionPlan]:
        stmt = select(ExpansionPlan).order_by(ExpansionPlan.created_at.desc())
        if company_id is not None:
            stmt = stmt.where(ExpansionPlan.company_id == company_id)
        stmt = stmt.offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def create(db: Session, data: ExpansionPlanCreate) -> ExpansionPlan:
        # Validate parent company exists
        company = db.scalars(select(Company).where(Company.id == data.company_id)).first()
        if not company:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Parent company with ID '{data.company_id}' does not exist.",
            )

        plan_id = data.id or uuid.uuid4()
        title = data.title or data.name or f"{company.name} Expansion Plan"
        target_country = data.target_country_code or "SG"
        budget = data.budget
        currency = data.currency or "INR"
        timeline = data.timeline or "3-6 months"
        factor_weights = data.factor_weights or data.factorWeights or {}
        profile_data = data.profile_data or data.profile or {}
        cost_overrides = data.cost_overrides or data.costOverrides or {}
        completed_checklist = data.completed_checklist or data.completedChecklistIds or []

        # Ensure profile_data contains core frontend details if present
        if data.selected_countries and "selectedCountries" not in profile_data:
            profile_data["selectedCountries"] = data.selected_countries
        if data.objectives and "objectives" not in profile_data:
            profile_data["objectives"] = data.objectives
        if data.priorities and "priorities" not in profile_data:
            profile_data["priorities"] = data.priorities

        plan = ExpansionPlan(
            id=plan_id,
            company_id=data.company_id,
            title=title,
            target_country_code=target_country,
            budget=budget,
            currency=currency,
            timeline=timeline,
            factor_weights=factor_weights,
            profile_data=profile_data,
            cost_overrides=cost_overrides,
            completed_checklist=completed_checklist,
        )
        db.add(plan)
        db.commit()
        db.refresh(plan)
        return plan

    @staticmethod
    def update(db: Session, plan: ExpansionPlan, data: ExpansionPlanUpdate) -> ExpansionPlan:
        update_data = data.model_dump(exclude_unset=True)

        if "company_id" in update_data and update_data["company_id"] is not None:
            new_company_id = update_data["company_id"]
            company = db.scalars(select(Company).where(Company.id == new_company_id)).first()
            if not company:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Cannot re-associate plan: Target company with ID '{new_company_id}' does not exist.",
                )
            plan.company_id = new_company_id

        if "title" in update_data or "name" in update_data:
            plan.title = update_data.get("title") or update_data.get("name")
        if "target_country_code" in update_data and update_data["target_country_code"] is not None:
            plan.target_country_code = update_data["target_country_code"]
        if "budget" in update_data and update_data["budget"] is not None:
            plan.budget = update_data["budget"]
        if "currency" in update_data and update_data["currency"] is not None:
            plan.currency = update_data["currency"]
        if "timeline" in update_data and update_data["timeline"] is not None:
            plan.timeline = update_data["timeline"]
        if "factor_weights" in update_data or "factorWeights" in update_data:
            plan.factor_weights = update_data.get("factor_weights") or update_data.get("factorWeights")
        if "profile_data" in update_data or "profile" in update_data:
            plan.profile_data = update_data.get("profile_data") or update_data.get("profile")
        if "cost_overrides" in update_data or "costOverrides" in update_data:
            plan.cost_overrides = update_data.get("cost_overrides") or update_data.get("costOverrides")
        if "completed_checklist" in update_data or "completedChecklistIds" in update_data:
            plan.completed_checklist = update_data.get("completed_checklist") or update_data.get("completedChecklistIds")

        db.add(plan)
        db.commit()
        db.refresh(plan)
        return plan

    @staticmethod
    def delete(db: Session, plan: ExpansionPlan) -> None:
        db.delete(plan)
        db.commit()
