"""
Pydantic v2 schemas for WorkforceRequirement resources.
Bridges frontend RoleRequirement format with Supabase workforce_requirements table.
"""

from datetime import datetime
import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class WorkforceRequirementBase(BaseModel):
    role_category: Optional[str] = None
    role: Optional[str] = None
    headcount: Optional[int] = Field(default=1, ge=1)
    count: Optional[int] = None
    experience_level: Optional[str] = "Mid"
    experience: Optional[str] = None
    hiring_preference: Optional[str] = "Local employee"
    preference: Optional[str] = None
    work_mode: Optional[str] = "On-site"
    expected_monthly_salary: Optional[float] = Field(default=0.0, ge=0.0)
    salary_expectation_monthly_usd: Optional[float] = None
    currency: Optional[str] = Field(default=None, pattern=r"^[A-Za-z]{3}$")

    # Additional frontend metadata (stored in the `details` JSON column)
    skill_level: Optional[str] = None
    languages: Optional[List[str]] = Field(default_factory=lambda: ["English"])
    language_requirement: Optional[str] = None
    qualification: Optional[str] = None

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def harmonize_fields(cls, data: dict):
        if isinstance(data, dict):
            # Role vs role_category
            if "role" in data and not data.get("role_category"):
                data["role_category"] = data["role"]
            elif "role_category" in data and not data.get("role"):
                data["role"] = data["role_category"]

            # Count vs headcount
            if "count" in data and not data.get("headcount"):
                data["headcount"] = data["count"]
            elif "headcount" in data and not data.get("count"):
                data["count"] = data["headcount"]

            # Experience vs experience_level
            if "experience" in data and not data.get("experience_level"):
                data["experience_level"] = data["experience"]
            elif "experience_level" in data and not data.get("experience"):
                data["experience"] = data["experience_level"]

            # Preference vs hiring_preference
            if "preference" in data and not data.get("hiring_preference"):
                data["hiring_preference"] = data["preference"]
            elif "hiring_preference" in data and not data.get("preference"):
                data["preference"] = data["hiring_preference"]

            # Salary: a value sent as salary_expectation_monthly_usd *is* USD; a value sent as
            # expected_monthly_salary is in `currency`. Never relabel one as the other.
            if data.get("salary_expectation_monthly_usd") is not None and data.get("expected_monthly_salary") is None:
                data["expected_monthly_salary"] = data["salary_expectation_monthly_usd"]
                data["currency"] = "USD"

        return data


class WorkforceRequirementCreate(WorkforceRequirementBase):
    id: Optional[uuid.UUID] = Field(default=None)


class WorkforceRequirementUpdate(BaseModel):
    role_category: Optional[str] = None
    role: Optional[str] = None
    headcount: Optional[int] = Field(default=None, ge=1)
    count: Optional[int] = None
    experience_level: Optional[str] = None
    experience: Optional[str] = None
    hiring_preference: Optional[str] = None
    preference: Optional[str] = None
    work_mode: Optional[str] = None
    expected_monthly_salary: Optional[float] = Field(default=None, ge=0.0)
    salary_expectation_monthly_usd: Optional[float] = None
    currency: Optional[str] = Field(default=None, pattern=r"^[A-Za-z]{3}$")
    skill_level: Optional[str] = None
    languages: Optional[List[str]] = None
    language_requirement: Optional[str] = None
    qualification: Optional[str] = None

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def harmonize_fields(cls, data: dict):
        if isinstance(data, dict):
            if "role" in data and not data.get("role_category"):
                data["role_category"] = data["role"]
            if "count" in data and not data.get("headcount"):
                data["headcount"] = data["count"]
            if "experience" in data and not data.get("experience_level"):
                data["experience_level"] = data["experience"]
            if "preference" in data and not data.get("hiring_preference"):
                data["hiring_preference"] = data["preference"]
            if data.get("salary_expectation_monthly_usd") is not None and data.get("expected_monthly_salary") is None:
                data["expected_monthly_salary"] = data["salary_expectation_monthly_usd"]
                data["currency"] = "USD"
        return data


class WorkforceRequirementResponse(BaseModel):
    id: uuid.UUID
    plan_id: uuid.UUID
    role_category: str
    role: str
    headcount: int
    count: int
    experience_level: Optional[str] = "Mid"
    experience: Optional[str] = "Mid"
    hiring_preference: Optional[str] = "Local employee"
    preference: Optional[str] = "Local employee"
    work_mode: Optional[str] = "On-site"
    expected_monthly_salary: float = 0.0
    # Only populated when the stored currency is USD; otherwise convert using `currency`.
    salary_expectation_monthly_usd: Optional[float] = None
    currency: str = "INR"
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: any):
        if hasattr(data, "role_category"):
            role_cat = getattr(data, "role_category")
            headcount = getattr(data, "headcount", 1)
            exp = getattr(data, "experience_level", "Mid")
            pref = getattr(data, "hiring_preference", "Local employee")
            salary = float(getattr(data, "expected_monthly_salary") or 0.0)

            return {
                "id": getattr(data, "id"),
                "plan_id": getattr(data, "plan_id"),
                "role_category": role_cat,
                "role": role_cat,
                "headcount": headcount,
                "count": headcount,
                "experience_level": exp,
                "experience": exp,
                "hiring_preference": pref,
                "preference": pref,
                "work_mode": getattr(data, "work_mode", "On-site") or "On-site",
                "expected_monthly_salary": salary,
                "salary_expectation_monthly_usd": salary if (getattr(data, "currency", "") or "").strip().upper() == "USD" else None,
                "currency": (getattr(data, "currency", "INR") or "INR").strip(),
                "details": getattr(data, "details", None) or {},
                "created_at": getattr(data, "created_at"),
            }
        return data
