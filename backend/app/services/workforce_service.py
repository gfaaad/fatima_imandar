"""
Service layer for WorkforceRequirement business logic and database transactions.
"""

from typing import List, Optional
import uuid
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.expansion_plan import ExpansionPlan
from app.models.workforce import WorkforceRequirement
from app.schemas.workforce import WorkforceRequirementCreate, WorkforceRequirementUpdate


class WorkforceService:
    @staticmethod
    def get_by_id(db: Session, workforce_id: uuid.UUID) -> Optional[WorkforceRequirement]:
        stmt = select(WorkforceRequirement).where(WorkforceRequirement.id == workforce_id)
        return db.scalars(stmt).first()

    @staticmethod
    def list_by_plan(db: Session, plan_id: uuid.UUID) -> List[WorkforceRequirement]:
        plan = db.scalars(select(ExpansionPlan).where(ExpansionPlan.id == plan_id)).first()
        if not plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Expansion plan with ID '{plan_id}' does not exist.",
            )

        stmt = select(WorkforceRequirement).where(WorkforceRequirement.plan_id == plan_id).order_by(WorkforceRequirement.created_at.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def create_for_plan(
        db: Session,
        plan_id: uuid.UUID,
        data: WorkforceRequirementCreate,
    ) -> WorkforceRequirement:
        plan = db.scalars(select(ExpansionPlan).where(ExpansionPlan.id == plan_id)).first()
        if not plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Cannot add workforce requirement: Expansion plan with ID '{plan_id}' does not exist.",
            )

        wf_id = data.id or uuid.uuid4()
        role = data.role_category or data.role or "Software / IT"
        headcount = data.headcount or data.count or 1
        experience = data.experience_level or data.experience or "Mid"
        preference = data.hiring_preference or data.preference or "Local employee"
        work_mode = data.work_mode or "On-site"
        salary = data.expected_monthly_salary if data.expected_monthly_salary is not None else (data.salary_expectation_monthly_usd or 0.0)
        currency = data.currency or plan.currency or "INR"

        workforce = WorkforceRequirement(
            id=wf_id,
            plan_id=plan_id,
            role_category=role,
            headcount=headcount,
            experience_level=experience,
            hiring_preference=preference,
            work_mode=work_mode,
            expected_monthly_salary=salary,
            currency=currency,
        )
        db.add(workforce)
        db.commit()
        db.refresh(workforce)
        return workforce

    @staticmethod
    def update(
        db: Session,
        workforce: WorkforceRequirement,
        data: WorkforceRequirementUpdate,
    ) -> WorkforceRequirement:
        update_data = data.model_dump(exclude_unset=True)

        if "role_category" in update_data or "role" in update_data:
            workforce.role_category = update_data.get("role_category") or update_data.get("role")
        if "headcount" in update_data or "count" in update_data:
            workforce.headcount = update_data.get("headcount") or update_data.get("count")
        if "experience_level" in update_data or "experience" in update_data:
            workforce.experience_level = update_data.get("experience_level") or update_data.get("experience")
        if "hiring_preference" in update_data or "preference" in update_data:
            workforce.hiring_preference = update_data.get("hiring_preference") or update_data.get("preference")
        if "work_mode" in update_data and update_data["work_mode"] is not None:
            workforce.work_mode = update_data["work_mode"]
        if "expected_monthly_salary" in update_data or "salary_expectation_monthly_usd" in update_data:
            salary = update_data.get("expected_monthly_salary")
            if salary is None:
                salary = update_data.get("salary_expectation_monthly_usd")
            workforce.expected_monthly_salary = salary
        if "currency" in update_data and update_data["currency"] is not None:
            workforce.currency = update_data["currency"]

        db.add(workforce)
        db.commit()
        db.refresh(workforce)
        return workforce

    @staticmethod
    def delete(db: Session, workforce: WorkforceRequirement) -> None:
        db.delete(workforce)
        db.commit()
