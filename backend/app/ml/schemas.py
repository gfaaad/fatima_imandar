"""Pydantic schemas for the ARGUS Machine Learning Readiness Score Pipeline.

Defines request and response models for model inference, dataset audits,
and model metadata inspection.
"""

import re
from typing import Dict, List, Literal, Optional, Any
from pydantic import BaseModel, Field, field_validator

from app.ml.config import SUPPORTED_BUSINESS_MODELS, SUPPORTED_INDUSTRIES


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


# Aliases the UI and older clients send, mapped to the categories the model was trained on.
_INDUSTRY_ALIASES = {
    **{_key(v): v for v in SUPPORTED_INDUSTRIES},
    "saas": "Software / SaaS", "software": "Software / SaaS", "aisoftware": "Software / SaaS",
    "ai": "Software / SaaS", "ecommerce": "E-commerce", "consulting": "Consulting / Professional Services",
    "professionalservices": "Consulting / Professional Services", "food": "Food / Hospitality",
    "hospitality": "Food / Hospitality", "health": "Healthcare", "fintech": "FinTech", "edtech": "EdTech",
}
_BUSINESS_MODEL_ALIASES = {
    **{_key(v): v for v in SUPPORTED_BUSINESS_MODELS},
    "saas": "Subscription", "service": "Services", "product": "Physical Product",
}


def normalize_industry(value: str) -> str:
    canonical = _INDUSTRY_ALIASES.get(_key(value or ""))
    if canonical is None:
        raise ValueError(f"Unsupported industry '{value}'. Allowed: {', '.join(SUPPORTED_INDUSTRIES)}")
    return canonical


def normalize_business_model(value: str) -> str:
    canonical = _BUSINESS_MODEL_ALIASES.get(_key(value or ""))
    if canonical is None:
        raise ValueError(
            f"Unsupported business model '{value}'. Allowed: {', '.join(SUPPORTED_BUSINESS_MODELS)}"
        )
    return canonical


class MlProfileRequest(BaseModel):
    """Input payload for ML readiness score prediction.
    
    Accepts startup profile attributes and destination country.
    """
    country: str = Field(..., description="Target destination country ISO-2 code ('SG', 'AE', 'DE') or name", json_schema_extra={"example": "SG"})
    industry: str = Field("FinTech", description="Industry (canonical name or alias)", json_schema_extra={"example": "FinTech"})
    business_model: str = Field("B2B", description="Business model (canonical name or alias)", json_schema_extra={"example": "B2B"})
    team_size: int = Field(5, ge=1, le=10000, description="Current employee count", json_schema_extra={"example": 10})
    annual_revenue: float = Field(100000.0, ge=0.0, description="Annual revenue in USD", json_schema_extra={"example": 250000.0})
    budget: float = Field(50000.0, ge=0.0, description="Allocated expansion budget in USD", json_schema_extra={"example": 75000.0})
    timeline_months: int = Field(6, ge=1, le=60, description="Planned expansion horizon in months", json_schema_extra={"example": 6})
    total_foreign_workers: Optional[int] = Field(None, ge=0, le=10000, description="Planned hires from abroad (omit if not planned yet)")
    total_local_workers: Optional[int] = Field(None, ge=0, le=10000, description="Planned local hires (omit if not planned yet)")
    company_size: Optional[str] = Field(None, max_length=40, description="Size band, e.g. '11-50 employees'")
    work_mode: Optional[Literal["On-site", "Hybrid", "Remote"]] = Field(None, description="Dominant work mode of the planned team")
    target_market: Optional[str] = Field(None, description="Target customer segment")
    target_customers: Optional[str] = Field(None, description="Specific target customer profile")
    strategic_goals: Optional[str] = Field("market_expansion", description="Primary expansion objective")
    weights: Optional[Dict[str, float]] = Field(
        None,
        description="Optional factor weights (market, cost, labour, regulatory, risk, businessEnvironment)"
    )

    @field_validator("industry")
    @classmethod
    def _industry(cls, v: str) -> str:
        return normalize_industry(v)

    @field_validator("business_model")
    @classmethod
    def _business_model(cls, v: str) -> str:
        # "Other" is offered by the UI but was never a training category; B2B is the
        # model's reference level, and the response carries a data-quality warning for it.
        if _key(v or "") == "other":
            return "B2B"
        return normalize_business_model(v)

    @field_validator("weights")
    @classmethod
    def _weights(cls, v: Optional[Dict[str, float]]) -> Optional[Dict[str, float]]:
        if v is None:
            return v
        allowed = {"market", "cost", "labour", "regulatory", "risk", "businessEnvironment"}
        unknown = set(v) - allowed
        if unknown:
            raise ValueError(f"Unknown weight keys: {sorted(unknown)}. Allowed: {sorted(allowed)}")
        if any(w < 0 for w in v.values()):
            raise ValueError("Weights must be non-negative")
        if v and sum(v.values()) <= 0:
            raise ValueError("At least one weight must be positive")
        return v


class FeatureContribution(BaseModel):
    """Explainability token representing a feature's relative importance or role."""
    feature_name: str
    relative_weight: float
    description: str


class MlPredictionResponse(BaseModel):
    """Structured response contract for ML readiness score prediction."""
    ml_readiness_score: float = Field(..., ge=0.0, le=100.0, description="ML-predicted expansion readiness score (0-100)")
    rule_based_readiness_score: float = Field(..., ge=0.0, le=100.0, description="Deterministic rule-based teacher score for comparison")
    score_delta: float = Field(..., description="Difference: ml_readiness_score - rule_based_readiness_score")
    destination_country: str = Field(..., description="Normalized ISO-2 destination country code")
    model_version: str = Field(..., description="Model artifact version")
    model_name: str = Field(..., description="Champion regressor algorithm name")
    prediction_type: str = Field(
        "surrogate_approximation",
        description="Type of prediction: 'surrogate_approximation' (approximates rule-based teacher) or 'empirical_outcome'"
    )
    explanation: Dict[str, Any] = Field(..., description="Feature relevance and score breakdown")
    data_quality_warnings: List[str] = Field(default_factory=list, description="Warnings regarding out-of-distribution or imputed values")
    limitations: List[str] = Field(..., description="Important disclosures, assumptions, and legal disclaimers")


class DatasetAuditResponse(BaseModel):
    """Dataset discovery and quality audit response."""
    status: str
    datasets_detected: int
    country_coverage: Dict[str, bool]
    files: List[Dict[str, Any]]
    recommendations: List[str]


class ModelMetadataResponse(BaseModel):
    """Inspection response describing the trained ML model artifact and metrics."""
    model_name: str
    model_version: str
    trained_at: str
    features: List[str]
    training_samples: int
    test_samples: int
    test_metrics: Dict[str, float]
    surrogate_teacher: str
    disclaimer: str
