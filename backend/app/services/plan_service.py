"""
Service layer for ExpansionPlan business logic and database transactions.
"""

from typing import List, Optional
import uuid
from app.core.auth import Principal
from app.core.errors import NotFoundError
from app.services.audit_service import diff_fields, record_audit
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models.company import Company
from app.models.expansion_plan import ExpansionPlan
from app.models.workforce import WorkforceRequirement
from app.schemas.expansion_plan import ExpansionPlanCreate, ExpansionPlanUpdate
from app.schemas.plan_snapshot import PlanSnapshot


_COMPANY_FIELDS = ("name", "headquarters_country", "industry", "business_scale", "expansion_objective",
                   "business_model", "annual_revenue_usd", "employee_count", "website")
_PLAN_FIELDS = ("title", "target_country_code", "budget", "currency", "timeline", "factor_weights",
                "profile_data", "cost_overrides", "completed_checklist", "current_step", "status")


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
        principal: Optional[Principal] = None,
    ) -> List[ExpansionPlan]:
        stmt = select(ExpansionPlan).order_by(ExpansionPlan.updated_at.desc())
        if principal is not None and not principal.is_dev:
            stmt = stmt.where(ExpansionPlan.workspace_id.in_(principal.workspace_ids or [uuid.UUID(int=0)]))
        if company_id is not None:
            stmt = stmt.where(ExpansionPlan.company_id == company_id)
        stmt = stmt.offset(skip).limit(limit)
        return list(db.scalars(stmt).all())

    @staticmethod
    def create(db: Session, data: ExpansionPlanCreate, principal: Optional[Principal] = None) -> ExpansionPlan:
        company = db.get(Company, data.company_id)
        if not company:
            raise NotFoundError("Parent company not found.")
        if principal is not None:
            principal.require(company.workspace_id, "analyst")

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
            workspace_id=company.workspace_id,
            created_by=None if principal is None or principal.is_dev else principal.user_id,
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
    def update(db: Session, plan: ExpansionPlan, data: ExpansionPlanUpdate,
               principal: Optional[Principal] = None) -> ExpansionPlan:
        update_data = data.model_dump(exclude_unset=True)

        if "company_id" in update_data and update_data["company_id"] is not None:
            new_company_id = update_data["company_id"]
            company = db.get(Company, new_company_id)
            if not company:
                raise NotFoundError("Target company not found.")
            if principal is not None:
                principal.require(company.workspace_id, "analyst")
            plan.company_id = new_company_id
            plan.workspace_id = company.workspace_id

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

    @staticmethod
    def upsert_snapshot(db: Session, plan_id: uuid.UUID, snap: PlanSnapshot,
                        principal: Optional[Principal] = None,
                        request_id: Optional[str] = None) -> tuple[ExpansionPlan, bool]:
        """Create or fully update company + plan + workforce in a single transaction.

        Returns (plan, created). Any failure rolls back every change.
        """
        try:
            plan = db.scalars(
                select(ExpansionPlan)
                .where(ExpansionPlan.id == plan_id)
                .options(selectinload(ExpansionPlan.workforce), selectinload(ExpansionPlan.company))
                .with_for_update(of=ExpansionPlan)
            ).first()
            created = plan is None
            # A client-chosen id that belongs to another workspace is reported as
            # not found, never overwritten.
            if plan is not None and principal is not None:
                principal.require(plan.workspace_id, "analyst")

            # --- company
            c = snap.company
            if plan is not None:
                company = plan.company
            elif c.id is not None:
                company = db.get(Company, c.id)
                if company is not None and principal is not None:
                    principal.require(company.workspace_id, "analyst")
            else:
                company = None
            if company is None:
                workspace_id = principal.require_active_workspace("analyst") if principal is not None else None
                company = Company(id=c.id or uuid.uuid4(), name=c.name, workspace_id=workspace_id,
                                  created_by=None if principal is None or principal.is_dev else principal.user_id,
                                  headquarters_country=c.headquarters_country, industry=c.industry)
                db.add(company)
            before_company = {f: getattr(company, f) for f in _COMPANY_FIELDS}
            before_plan = {} if created else {f: getattr(plan, f) for f in _PLAN_FIELDS}
            company.name = c.name
            company.headquarters_country = c.headquarters_country
            company.industry = c.industry
            company.business_scale = c.business_scale
            company.expansion_objective = c.expansion_objective
            for f in ("business_model", "annual_revenue_usd", "employee_count", "website"):
                if f in c.model_fields_set:
                    setattr(company, f, getattr(c, f))
            db.flush()

            # --- plan
            if plan is None:
                plan = ExpansionPlan(id=plan_id, company_id=company.id, title=snap.title,
                                     created_by=None if principal is None or principal.is_dev else principal.user_id)
                db.add(plan)
            plan.company_id = company.id
            plan.workspace_id = company.workspace_id
            plan.title = snap.title
            plan.target_country_code = snap.target_country_code
            plan.budget = snap.budget
            plan.currency = snap.currency
            plan.timeline = snap.timeline
            plan.factor_weights = snap.factor_weights
            plan.profile_data = snap.profile_data
            plan.cost_overrides = snap.cost_overrides
            plan.completed_checklist = snap.completed_checklist
            if snap.current_step is not None:
                plan.current_step = snap.current_step
            if snap.workflow_state is not None:
                plan.workflow_state = snap.workflow_state
            if snap.status is not None:
                plan.status = snap.status
            db.flush()

            # --- workforce (full replacement of the set, matched by id)
            if snap.workforce is not None:
                existing = {w.id: w for w in (plan.workforce if not created else [])}
                keep = set()
                for item in snap.workforce:
                    row = existing.get(item.id) if item.id else None
                    if row is None:
                        row = WorkforceRequirement(id=item.id or uuid.uuid4(), plan_id=plan.id,
                                                   role_category=item.role_category)
                        db.add(row)
                    row.role_category = item.role_category
                    row.headcount = item.headcount
                    row.experience_level = item.experience_level
                    row.hiring_preference = item.hiring_preference
                    row.work_mode = item.work_mode
                    row.expected_monthly_salary = item.expected_monthly_salary
                    row.currency = item.currency
                    row.details = item.details
                    keep.add(row.id)
                removed = 0
                for wid, row in existing.items():
                    if wid not in keep:
                        db.delete(row)
                        removed += 1
                workforce_change = {"roles": {"from": len(existing), "to": len(snap.workforce)}} \
                    if (created or removed or len(existing) != len(snap.workforce)) else {}
            else:
                workforce_change = {}

            changes = diff_fields(before_company, {f: getattr(company, f) for f in _COMPANY_FIELDS})
            changes = {f"company.{k}": v for k, v in changes.items()}
            plan_after = {f: getattr(plan, f) for f in _PLAN_FIELDS}
            changes.update(diff_fields(before_plan, plan_after) if not created else
                           {k: {"from": None, "to": v} for k, v in plan_after.items() if k in ("title", "target_country_code", "budget", "currency")})
            changes.update(workforce_change)
            if created or changes:
                record_audit(db, principal, "plan.created" if created else "plan.updated", "expansion_plan",
                             plan.id, plan.workspace_id, changes, request_id)

            db.commit()
        except Exception:
            db.rollback()
            raise

        return PlanService.get_by_id(db, plan_id, load_relations=True), created
