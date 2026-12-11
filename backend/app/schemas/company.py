"""Pydantic v2 schemas for companies.

Every field in the response is a stored value; unknown values are null rather
than invented defaults. Frontend aliases (current_country, company_size,
current_employees) are accepted on input and echoed on output.
"""

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _harmonize(data: Any) -> Any:
    if isinstance(data, dict):
        data = dict(data)
        if data.get("current_country") and not data.get("headquarters_country"):
            data["headquarters_country"] = data["current_country"]
        if data.get("company_size") and not data.get("business_scale"):
            data["business_scale"] = data["company_size"]
        if data.get("current_employees") is not None and data.get("employee_count") is None:
            data["employee_count"] = data["current_employees"]
    return data


class CompanyFields(BaseModel):
    business_scale: Optional[str] = Field(None, max_length=100, description="Headcount band, e.g. 11-50 employees")
    expansion_objective: Optional[str] = Field(None, max_length=255)
    business_model: Optional[str] = Field(None, max_length=100)
    annual_revenue_usd: Optional[float] = Field(None, ge=0)
    employee_count: Optional[int] = Field(None, ge=0, le=10_000_000)
    website: Optional[str] = Field(None, max_length=500, pattern=r"^https?://")

    model_config = ConfigDict(extra="ignore")


class CompanyCreate(CompanyFields):
    id: Optional[uuid.UUID] = None
    name: str = Field(..., min_length=1, max_length=255)
    headquarters_country: str = Field(..., min_length=2, max_length=100)
    industry: str = Field(..., min_length=1, max_length=100)

    @model_validator(mode="before")
    @classmethod
    def _aliases(cls, data: Any) -> Any:
        return _harmonize(data)


class CompanyUpdate(CompanyFields):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    headquarters_country: Optional[str] = Field(None, min_length=2, max_length=100)
    industry: Optional[str] = Field(None, min_length=1, max_length=100)

    @model_validator(mode="before")
    @classmethod
    def _aliases(cls, data: Any) -> Any:
        return _harmonize(data)


class CompanyResponse(BaseModel):
    id: uuid.UUID
    workspace_id: Optional[uuid.UUID] = None
    name: str
    headquarters_country: str
    current_country: str
    industry: str
    business_scale: Optional[str] = None
    company_size: Optional[str] = None
    expansion_objective: Optional[str] = None
    business_model: Optional[str] = None
    annual_revenue_usd: Optional[float] = None
    employee_count: Optional[int] = None
    current_employees: Optional[int] = None
    website: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def _from_orm(cls, data: Any) -> Any:
        if hasattr(data, "headquarters_country") and not isinstance(data, dict):
            revenue = getattr(data, "annual_revenue_usd", None)
            return {
                "id": data.id,
                "workspace_id": getattr(data, "workspace_id", None),
                "name": data.name,
                "headquarters_country": data.headquarters_country,
                "current_country": data.headquarters_country,
                "industry": data.industry,
                "business_scale": data.business_scale,
                "company_size": data.business_scale,
                "expansion_objective": data.expansion_objective,
                "business_model": getattr(data, "business_model", None),
                "annual_revenue_usd": float(revenue) if revenue is not None else None,
                "employee_count": getattr(data, "employee_count", None),
                "current_employees": getattr(data, "employee_count", None),
                "website": getattr(data, "website", None),
                "created_at": data.created_at,
                "updated_at": data.updated_at,
            }
        return data
