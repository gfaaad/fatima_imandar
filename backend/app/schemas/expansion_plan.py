"""
Pydantic v2 schemas for ExpansionPlan resources.
Bridges frontend ExpansionPlan format with Supabase expansion_plans table.
"""

from datetime import datetime
import uuid
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.exc import NoInspectionAvailable
from app.schemas.company import CompanyResponse
from app.schemas.workforce import WorkforceRequirementResponse


def _unloaded_attrs(obj) -> set:
    try:
        return set(sa_inspect(obj).unloaded)
    except NoInspectionAvailable:
        return set()


class ExpansionPlanBase(BaseModel):
    title: Optional[str] = None
    name: Optional[str] = None
    target_country_code: Optional[str] = "SG"
    budget: Optional[float] = None
    currency: Optional[str] = "INR"
    timeline: Optional[str] = "3-6 months"
    factor_weights: Dict[str, Any] = Field(default_factory=dict)
    factorWeights: Optional[Dict[str, Any]] = None
    profile_data: Dict[str, Any] = Field(default_factory=dict)
    profile: Optional[Dict[str, Any]] = None
    cost_overrides: Dict[str, float] = Field(default_factory=dict)
    costOverrides: Optional[Dict[str, float]] = None
    completed_checklist: List[str] = Field(default_factory=list)
    completedChecklistIds: Optional[List[str]] = None
    selected_countries: Optional[List[str]] = None
    selectedCountries: Optional[List[str]] = None
    objectives: Optional[List[str]] = None
    priorities: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def harmonize_fields(cls, data: dict):
        if isinstance(data, dict):
            # Name vs Title
            if "name" in data and not data.get("title"):
                data["title"] = data["name"]
            elif "title" in data and not data.get("name"):
                data["name"] = data["title"]

            # Factor weights
            if "factorWeights" in data and not data.get("factor_weights"):
                data["factor_weights"] = data["factorWeights"]
            elif "factor_weights" in data and not data.get("factorWeights"):
                data["factorWeights"] = data["factor_weights"]

            # Cost overrides
            if "costOverrides" in data and not data.get("cost_overrides"):
                data["cost_overrides"] = data["costOverrides"]
            elif "cost_overrides" in data and not data.get("costOverrides"):
                data["costOverrides"] = data["cost_overrides"]

            # Completed checklist
            if "completedChecklistIds" in data and not data.get("completed_checklist"):
                data["completed_checklist"] = data["completedChecklistIds"]
            elif "completed_checklist" in data and not data.get("completedChecklistIds"):
                data["completedChecklistIds"] = data["completed_checklist"]

            # Selected countries
            if "selectedCountries" in data and not data.get("selected_countries"):
                data["selected_countries"] = data["selectedCountries"]

            # Profile data
            profile = data.get("profile") or data.get("profile_data") or {}
            if "profile" in data and not data.get("profile_data"):
                data["profile_data"] = profile
            elif "profile_data" in data and not data.get("profile"):
                data["profile"] = data["profile_data"]

            # Budget & currency extraction from profile if not explicit
            if data.get("budget") is None and isinstance(profile, dict):
                data["budget"] = profile.get("expansionBudgetHomeCurrency") or profile.get("expansionBudgetUSD")
            if not data.get("currency") and isinstance(profile, dict):
                data["currency"] = profile.get("homeCurrency") or "INR"
            if not data.get("timeline") and isinstance(profile, dict):
                data["timeline"] = profile.get("timeline") or "3-6 months"

        return data


class ExpansionPlanCreate(ExpansionPlanBase):
    company_id: uuid.UUID = Field(..., description="ID of the parent company")
    id: Optional[uuid.UUID] = Field(default=None)


class ExpansionPlanUpdate(BaseModel):
    title: Optional[str] = None
    name: Optional[str] = None
    company_id: Optional[uuid.UUID] = None
    target_country_code: Optional[str] = None
    budget: Optional[float] = None
    currency: Optional[str] = None
    timeline: Optional[str] = None
    factor_weights: Optional[Dict[str, Any]] = None
    factorWeights: Optional[Dict[str, Any]] = None
    profile_data: Optional[Dict[str, Any]] = None
    profile: Optional[Dict[str, Any]] = None
    cost_overrides: Optional[Dict[str, float]] = None
    costOverrides: Optional[Dict[str, float]] = None
    completed_checklist: Optional[List[str]] = None
    completedChecklistIds: Optional[List[str]] = None

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def harmonize_fields(cls, data: dict):
        if isinstance(data, dict):
            if "name" in data and not data.get("title"):
                data["title"] = data["name"]
            if "factorWeights" in data and not data.get("factor_weights"):
                data["factor_weights"] = data["factorWeights"]
            if "costOverrides" in data and not data.get("cost_overrides"):
                data["cost_overrides"] = data["costOverrides"]
            if "completedChecklistIds" in data and not data.get("completed_checklist"):
                data["completed_checklist"] = data["completedChecklistIds"]
            if "profile" in data and not data.get("profile_data"):
                data["profile_data"] = data["profile"]
        return data


class ExpansionPlanResponse(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    title: str
    name: str
    target_country_code: Optional[str] = "SG"
    budget: Optional[float] = None
    currency: str = "INR"
    timeline: Optional[str] = "3-6 months"
    factor_weights: Dict[str, Any] = Field(default_factory=dict)
    factorWeights: Dict[str, Any] = Field(default_factory=dict)
    profile_data: Dict[str, Any] = Field(default_factory=dict)
    profile: Dict[str, Any] = Field(default_factory=dict)
    cost_overrides: Dict[str, float] = Field(default_factory=dict)
    costOverrides: Dict[str, float] = Field(default_factory=dict)
    completed_checklist: List[str] = Field(default_factory=list)
    completedChecklistIds: List[str] = Field(default_factory=list)
    status: Optional[str] = "draft"
    current_step: Optional[int] = None
    workflow_state: Dict[str, Any] = Field(default_factory=dict)
    workspace_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: any):
        if hasattr(data, "title"):
            title = getattr(data, "title", "")
            factor_weights = getattr(data, "factor_weights", {}) or {}
            profile_data = getattr(data, "profile_data", {}) or {}
            cost_overrides = getattr(data, "cost_overrides", {}) or {}
            completed_checklist = getattr(data, "completed_checklist", []) or []
            budget = float(getattr(data, "budget")) if getattr(data, "budget", None) is not None else None

            res = {
                "id": getattr(data, "id"),
                "company_id": getattr(data, "company_id"),
                "title": title,
                "name": title,
                "target_country_code": getattr(data, "target_country_code", "SG"),
                "budget": budget,
                "currency": getattr(data, "currency", "INR"),
                "timeline": getattr(data, "timeline", "3-6 months"),
                "factor_weights": factor_weights,
                "factorWeights": factor_weights,
                "profile_data": profile_data,
                "profile": profile_data,
                "cost_overrides": cost_overrides,
                "costOverrides": cost_overrides,
                "completed_checklist": completed_checklist,
                "completedChecklistIds": completed_checklist,
                "status": getattr(data, "status", None) or "draft",
                "current_step": getattr(data, "current_step", None),
                "workflow_state": getattr(data, "workflow_state", None) or {},
                "workspace_id": getattr(data, "workspace_id", None),
                "created_at": getattr(data, "created_at"),
                "updated_at": getattr(data, "updated_at"),
            }
            # Only include relationships that are already loaded. hasattr()/getattr() on an
            # unloaded relationship would trigger a lazy query per plan (N+1 on list endpoints).
            unloaded = _unloaded_attrs(data)
            if "workforce" not in unloaded and hasattr(data, "workforce"):
                res["workforce"] = getattr(data, "workforce")
            if "company" not in unloaded and hasattr(data, "company"):
                res["company"] = getattr(data, "company")
            return res
        return data


class ExpansionPlanDetailResponse(ExpansionPlanResponse):
    workforce: List[WorkforceRequirementResponse] = Field(default_factory=list)
    company: Optional[CompanyResponse] = None

    model_config = ConfigDict(from_attributes=True)
