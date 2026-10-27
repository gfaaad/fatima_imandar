"""
Pydantic v2 schemas for Company resources.
Supports both Supabase columns and frontend field conventions.
"""

from datetime import datetime
import uuid
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class CompanyBase(BaseModel):
    name: str = Field(..., min_length=1, description="Company name")
    headquarters_country: Optional[str] = Field(default=None, description="Country of origin")
    current_country: Optional[str] = Field(default=None, description="Frontend alias for headquarters country")
    industry: str = Field(..., min_length=1, description="Industry sector (e.g. Software / SaaS)")
    business_scale: Optional[str] = Field(default="11-50 employees", description="Company headcount scale")
    company_size: Optional[str] = Field(default=None, description="Frontend alias for business_scale")
    expansion_objective: Optional[str] = Field(default=None, description="Primary expansion goal")

    # Additional profile fields accepted from frontend
    annual_revenue_usd: Optional[float] = Field(default=0.0)
    current_revenue_text: Optional[str] = Field(default=None)
    current_employees: Optional[int] = Field(default=1)
    expansion_budget_usd: Optional[float] = Field(default=0.0)
    expansion_budget_home_currency: Optional[float] = Field(default=0.0)
    home_currency: Optional[str] = Field(default="USD")
    timeline: Optional[str] = Field(default="3-6 months")
    has_physical_products: Optional[bool] = Field(default=False)

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def harmonize_fields(cls, data: dict):
        if isinstance(data, dict):
            # Headquarters country vs current_country
            if "current_country" in data and not data.get("headquarters_country"):
                data["headquarters_country"] = data["current_country"]
            elif "headquarters_country" in data and not data.get("current_country"):
                data["current_country"] = data["headquarters_country"]

            if not data.get("headquarters_country") and not data.get("current_country"):
                raise ValueError("Either current_country or headquarters_country is required")

            # Business scale vs company_size
            if "company_size" in data and not data.get("business_scale"):
                data["business_scale"] = data["company_size"]
            elif "business_scale" in data and not data.get("company_size"):
                data["company_size"] = data["business_scale"]
        return data


class CompanyCreate(CompanyBase):
    id: Optional[uuid.UUID] = Field(default=None)


class CompanyUpdate(BaseModel):
    name: Optional[str] = None
    headquarters_country: Optional[str] = None
    current_country: Optional[str] = None
    industry: Optional[str] = None
    business_scale: Optional[str] = None
    company_size: Optional[str] = None
    expansion_objective: Optional[str] = None

    model_config = ConfigDict(extra="ignore")

    @model_validator(mode="before")
    @classmethod
    def harmonize_fields(cls, data: dict):
        if isinstance(data, dict):
            if "current_country" in data and not data.get("headquarters_country"):
                data["headquarters_country"] = data["current_country"]
            if "company_size" in data and not data.get("business_scale"):
                data["business_scale"] = data["company_size"]
        return data


class CompanyResponse(BaseModel):
    id: uuid.UUID
    name: str
    headquarters_country: str
    current_country: str
    industry: str
    business_scale: Optional[str] = "11-50 employees"
    company_size: Optional[str] = "11-50 employees"
    expansion_objective: Optional[str] = None
    annual_revenue_usd: Optional[float] = 0.0
    current_revenue_text: Optional[str] = None
    current_employees: Optional[int] = 1
    expansion_budget_usd: Optional[float] = 0.0
    expansion_budget_home_currency: Optional[float] = 0.0
    home_currency: Optional[str] = "USD"
    timeline: Optional[str] = "3-6 months"
    has_physical_products: Optional[bool] = False
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @model_validator(mode="before")
    @classmethod
    def populate_aliases(cls, data: any):
        if hasattr(data, "headquarters_country"):
            return {
                "id": getattr(data, "id"),
                "name": getattr(data, "name"),
                "headquarters_country": getattr(data, "headquarters_country"),
                "current_country": getattr(data, "headquarters_country"),
                "industry": getattr(data, "industry"),
                "business_scale": getattr(data, "business_scale", "11-50 employees") or "11-50 employees",
                "company_size": getattr(data, "business_scale", "11-50 employees") or "11-50 employees",
                "expansion_objective": getattr(data, "expansion_objective", None),
                "annual_revenue_usd": getattr(data, "annual_revenue_usd", 0.0) or 0.0,
                "current_revenue_text": getattr(data, "current_revenue_text", None),
                "current_employees": getattr(data, "current_employees", 1) or 1,
                "expansion_budget_usd": getattr(data, "expansion_budget_usd", 0.0) or 0.0,
                "expansion_budget_home_currency": getattr(data, "expansion_budget_home_currency", 0.0) or 0.0,
                "home_currency": getattr(data, "home_currency", "USD") or "USD",
                "timeline": getattr(data, "timeline", "3-6 months") or "3-6 months",
                "has_physical_products": getattr(data, "has_physical_products", False) or False,
                "created_at": getattr(data, "created_at"),
                "updated_at": getattr(data, "updated_at"),
            }
        return data
