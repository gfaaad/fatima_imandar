"""Full-plan snapshot contract used by PUT /plans/{plan_id}/snapshot.

The client generates the plan UUID, so the call is idempotent: retrying after a
timeout updates the same plan instead of creating a duplicate. Company, plan and
the complete workforce set are written in one database transaction.
"""

import uuid
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.expansion_plan import ExpansionPlanDetailResponse


class SnapshotCompany(BaseModel):
    id: Optional[uuid.UUID] = None
    name: str = Field(..., min_length=1, max_length=255)
    headquarters_country: str = Field(..., min_length=2, max_length=100)
    industry: str = Field(..., min_length=1, max_length=100)
    business_scale: Optional[str] = Field(None, max_length=100)
    expansion_objective: Optional[str] = Field(None, max_length=255)
    business_model: Optional[str] = Field(None, max_length=100)
    annual_revenue_usd: Optional[float] = Field(None, ge=0)
    employee_count: Optional[int] = Field(None, ge=0)
    website: Optional[str] = Field(None, max_length=500, pattern=r"^https?://")

    model_config = ConfigDict(extra="ignore")


class SnapshotWorkforceItem(BaseModel):
    id: Optional[uuid.UUID] = None
    role_category: str = Field(..., min_length=1, max_length=100)
    headcount: int = Field(1, ge=1, le=10000)
    experience_level: Optional[str] = Field(None, max_length=50)
    hiring_preference: Optional[str] = Field(None, max_length=100)
    work_mode: Optional[str] = Field("On-site", max_length=50)
    expected_monthly_salary: float = Field(0.0, ge=0.0)
    currency: str = Field("USD", pattern=r"^[A-Z]{3}$")
    # languages, language requirement, qualification, skill level …
    details: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(extra="ignore")


class PlanSnapshot(BaseModel):
    company: SnapshotCompany
    title: str = Field(..., min_length=1, max_length=255)
    # None while the expansion form has not reached the target-markets step.
    target_country_code: Optional[str] = Field(None, pattern=r"^[A-Z]{2}$")
    budget: Optional[float] = Field(None, ge=0.0)
    currency: str = Field("INR", pattern=r"^[A-Z]{3}$")
    timeline: Optional[str] = Field(None, max_length=50)
    factor_weights: Dict[str, Any] = Field(default_factory=dict)
    profile_data: Dict[str, Any] = Field(default_factory=dict)
    cost_overrides: Dict[str, float] = Field(default_factory=dict)
    completed_checklist: List[str] = Field(default_factory=list)
    status: Optional[Literal["draft", "in_review", "approved", "archived"]] = None
    current_step: Optional[int] = Field(None, ge=1, le=11)
    workflow_state: Optional[Dict[str, Any]] = None
    # None = leave workforce untouched; [] = remove all roles.
    workforce: Optional[List[SnapshotWorkforceItem]] = None

    model_config = ConfigDict(extra="ignore")


class PlanSnapshotResponse(BaseModel):
    created: bool
    plan: ExpansionPlanDetailResponse
