"""Per-plan analytics: risk assessment and Monte Carlo cost simulation."""

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_principal
from app.db.session import get_db
from app.models.platform import RiskAssessment, SimulationRun
from app.services import monte_carlo, risk_engine
from app.services.access import plan_for
from app.services.audit_service import record_audit

router = APIRouter(prefix="/plans/{plan_id}", tags=["Analytics"])


def _plan_inputs(plan) -> Dict[str, Any]:
    profile = plan.profile_data or {}
    workforce = list(plan.workforce or [])
    headcount = sum(w.headcount for w in workforce) or 1
    foreign = sum(w.headcount for w in workforce if (w.hiring_preference or "").lower().startswith("foreign"))
    timeline = str(plan.timeline or profile.get("timeline") or "6")
    digits = "".join(ch if ch.isdigit() else " " for ch in timeline).split()
    return {
        "home_currency": (plan.currency or "INR").strip(),
        "budget_usd": profile.get("expansionBudgetUSD") or 0,
        "headcount": headcount,
        "foreign_hire_share": foreign / headcount,
        "timeline_months": int(digits[-1]) if digits else 6,
    }


@router.post("/risk", summary="Compute and store a risk assessment for a country")
async def compute_risk(plan_id: uuid.UUID, request: Request,
                       country: str = Query("SG", pattern=r"^[A-Za-z]{2}$", description="ISO-2 country code"),
                       db: Session = Depends(get_db), principal: Principal = Depends(get_principal)) -> Dict[str, Any]:
    plan = plan_for(db, principal, plan_id, "analyst")
    _ = list(plan.workforce)  # load before leaving the sync context
    inputs = _plan_inputs(plan)
    result = await risk_engine.assess_country_risk(country.upper(), inputs)
    result["plan_inputs"] = inputs
    result["persisted"] = False
    if plan.workspace_id is not None:
        row = RiskAssessment(workspace_id=plan.workspace_id, plan_id=plan.id, created_by=None if principal.is_dev else principal.user_id,
                             country_code=result["country_code"], method_version=result["method_version"], results=result)
        db.add(row)
        record_audit(db, principal, "risk.assessed", "expansion_plan", plan.id, plan.workspace_id,
                     {"country": {"from": None, "to": result["country_code"]}, "overall": {"from": None, "to": result["overall_score"]}},
                     getattr(request.state, "request_id", None))
        db.commit()
        result["persisted"] = True
        result["id"] = str(row.id)
    return result


@router.get("/risk", summary="Stored risk assessments (newest first)")
def list_risk(plan_id: uuid.UUID, db: Session = Depends(get_db), principal: Principal = Depends(get_principal)) -> List[Dict[str, Any]]:
    plan_for(db, principal, plan_id, "viewer")
    rows = db.scalars(select(RiskAssessment).where(RiskAssessment.plan_id == plan_id)
                      .order_by(RiskAssessment.created_at.desc()).limit(20)).all()
    return [{"id": str(r.id), "created_at": r.created_at.isoformat(), **r.results} for r in rows]


class CostLine(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    low: float = Field(..., ge=0)
    most_likely: float = Field(..., ge=0)
    high: float = Field(..., ge=0)
    fx_exposed: bool = True

    @model_validator(mode="after")
    def _order(self):
        if not (self.low <= self.most_likely <= self.high):
            raise ValueError(f"'{self.name}': require low ≤ most_likely ≤ high")
        return self


class SimulationRequest(BaseModel):
    country_code: str = Field(..., pattern=r"^[A-Za-z]{2}$")
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    lines: List[CostLine] = Field(..., min_length=1, max_length=60)
    iterations: int = Field(10000, ge=100, le=100000)
    seed: Optional[int] = Field(None, ge=0, le=2**53)
    fx_volatility_pct: Optional[float] = Field(None, ge=0, le=100, description="Omit to use measured ECB volatility")
    budget: Optional[float] = Field(None, ge=0)


@router.post("/simulations", summary="Run a seedable Monte Carlo cost simulation")
async def simulate(plan_id: uuid.UUID, body: SimulationRequest, request: Request,
                   db: Session = Depends(get_db), principal: Principal = Depends(get_principal)) -> Dict[str, Any]:
    plan = plan_for(db, principal, plan_id, "analyst")
    seed = body.seed if body.seed is not None else int(uuid.uuid4().int % (2**31))
    fx_note = "user-specified"
    fx_vol = body.fx_volatility_pct
    if fx_vol is None:
        fx = await risk_engine.fx_volatility(body.country_code.upper(), (plan.currency or "INR").strip())
        fx_vol = fx.get("annualised_vol_pct", 0.0) if fx.get("available") else 0.0
        fx_note = fx.get("note", "") + ("" if fx.get("available") else " — FX shock disabled")
    results = monte_carlo.run_simulation([l.model_dump() for l in body.lines], body.iterations, seed, fx_vol, body.budget)
    assumptions = {**body.model_dump(exclude={"seed"}), "fx_volatility_pct": fx_vol, "fx_volatility_source": fx_note,
                   "distribution": "triangular(low, most_likely, high) per line; FX shock ~ Normal(0, σ) on FX-exposed lines"}
    out = {"seed": seed, "assumptions": assumptions, "results": results, "persisted": False}
    if plan.workspace_id is not None:
        row = SimulationRun(workspace_id=plan.workspace_id, plan_id=plan.id, created_by=None if principal.is_dev else principal.user_id,
                            country_code=body.country_code.upper(), seed=seed, iterations=body.iterations,
                            assumptions=assumptions, results=results)
        db.add(row)
        record_audit(db, principal, "simulation.run", "expansion_plan", plan.id, plan.workspace_id,
                     {"p50": {"from": None, "to": results["p50"]}, "seed": {"from": None, "to": seed}},
                     getattr(request.state, "request_id", None))
        db.commit()
        out.update(persisted=True, id=str(row.id))
    return out


@router.get("/simulations", summary="Stored simulations (newest first)")
def list_simulations(plan_id: uuid.UUID, db: Session = Depends(get_db),
                     principal: Principal = Depends(get_principal)) -> List[Dict[str, Any]]:
    plan_for(db, principal, plan_id, "viewer")
    rows = db.scalars(select(SimulationRun).where(SimulationRun.plan_id == plan_id)
                      .order_by(SimulationRun.created_at.desc()).limit(20)).all()
    return [{"id": str(r.id), "created_at": r.created_at.isoformat(), "seed": r.seed, "country_code": r.country_code,
             "assumptions": r.assumptions, "results": r.results} for r in rows]
