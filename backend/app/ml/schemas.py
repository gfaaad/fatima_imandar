"""Pydantic schemas for the ARGUS Machine Learning Readiness Score Pipeline.

Defines request and response models for model inference, dataset audits,
and model metadata inspection.
"""

from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class MlProfileRequest(BaseModel):
    """Input payload for ML readiness score prediction.
    
    Accepts startup profile attributes and destination country.
    """
    country: str = Field(..., description="Target destination country ISO-2 code ('SG', 'AE', 'DE') or name", example="SG")
    industry: str = Field("fintech", description="Industry domain", example="fintech")
    business_model: str = Field("b2b", description="Business model (e.g. b2b, b2c, saas, marketplace)", example="b2b")
    team_size: int = Field(5, ge=1, le=10000, description="Current employee count", example=10)
    annual_revenue: float = Field(100000.0, ge=0.0, description="Annual revenue in USD", example=250000.0)
    budget: float = Field(50000.0, ge=0.0, description="Allocated expansion budget in USD", example=75000.0)
    timeline_months: int = Field(6, ge=1, le=60, description="Planned expansion horizon in months", example=6)
    target_market: Optional[str] = Field(None, description="Target customer segment")
    target_customers: Optional[str] = Field(None, description="Specific target customer profile")
    strategic_goals: Optional[str] = Field("market_expansion", description="Primary expansion objective")
    weights: Optional[Dict[str, float]] = Field(
        None,
        description="Optional pillar weight overrides (cost, legal, labor, tax, infrastructure, market)"
    )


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
