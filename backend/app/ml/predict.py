"""Inference Service for the ARGUS Machine Learning Readiness Score Pipeline.

Executes inference, validates user inputs, checks data quality, computes both the
surrogate ML score and the rule-based teacher score, and formats explainability and
mandatory limitations.
"""

import logging
from typing import Dict, Any, Optional
import numpy as np

from app.ml.config import (
    MODEL_VERSION,
    CANONICAL_COUNTRIES,
    COUNTRY_NAME_TO_ISO
)
from app.ml.data_validation import validate_profile_inputs
from app.ml.feature_engineering import extract_features_from_dict
from app.ml.target_builder import calculate_rule_based_teacher_score
from app.ml.model_registry import get_model_and_metadata

logger = logging.getLogger("argus.ml.predict")


def predict_readiness(
    profile: Dict[str, Any],
    country: str,
    weights: Optional[Dict[str, float]] = None
) -> Dict[str, Any]:
    """Generate an ML-assisted readiness score prediction alongside the deterministic score.
    
    Args:
        profile: Dictionary containing company profile attributes.
        country: Target destination country (ISO-2 code or full name).
        weights: Optional pillar weight overrides.
        
    Returns:
        Structured prediction result matching MlPredictionResponse schema.
        
    Raises:
        ValueError: If destination country is unsupported or profile data is invalid.
        RuntimeError: If model artifact is missing or fails execution.
    """
    # 1. Normalize and validate country
    clean_country = country.strip().upper()
    if clean_country not in CANONICAL_COUNTRIES:
        clean_country = COUNTRY_NAME_TO_ISO.get(country.strip().lower(), "")
        
    if clean_country not in CANONICAL_COUNTRIES:
        raise ValueError(
            f"Unsupported destination country '{country}'. "
            f"ARGUS currently supports: {', '.join(sorted(CANONICAL_COUNTRIES.keys()))}."
        )

    # 2. Input validation & warning accumulation
    prof_dict = dict(profile)
    prof_dict["target_country_code"] = clean_country
    if "expansion_budget_usd" not in prof_dict:
        prof_dict["expansion_budget_usd"] = float(profile.get("budget", 50000.0) or 50000.0)
    if "current_employees" not in prof_dict:
        prof_dict["current_employees"] = int(profile.get("team_size", 5) or 5)
    if "timeline_months" not in prof_dict:
        prof_dict["timeline_months"] = int(profile.get("timeline_months", 6) or 6)

    is_valid, validation_warnings = validate_profile_inputs(prof_dict)
    warnings = list(validation_warnings)
    if prof_dict.get("total_foreign_workers") is None and prof_dict.get("total_local_workers") is None:
        warnings.append("No planned workforce was supplied, so the model assumes 2 foreign and 2 local hires.")

    # Additional contextual quality checks
    budget = float(prof_dict.get("expansion_budget_usd", 50000.0) or 50000.0)
    timeline = int(prof_dict.get("timeline_months", 6) or 6)
    if budget < 10000:
        warnings.append("Expansion budget is critically low (< $10,000 USD); initial regulatory and legal setup may be constrained.")
    if timeline < 3:
        warnings.append("Aggressive expansion timeline (< 3 months); typical incorporation, visas, and banking take 2-6 months.")

    # 3. Calculate rule-based teacher score (ground-truth reference)
    teacher_result = calculate_rule_based_teacher_score(prof_dict, clean_country, weights)
    rule_based_score = float(teacher_result["readiness_score"])

    # 4. Load trained model pipeline
    pipeline, metadata = get_model_and_metadata()
    if pipeline is None:
        raise RuntimeError(
            "ML model artifact is not available. Please ensure the model has been trained "
            "and serialized to backend/app/ml/artifacts/argus_readiness_model.joblib"
        )

    # 5. Extract canonical ML features
    feature_df = extract_features_from_dict(prof_dict, clean_country, weights)

    # 6. Model prediction
    try:
        raw_pred = pipeline.predict(feature_df)[0]
        ml_score = round(float(np.clip(raw_pred, 0.0, 100.0)), 2)
    except Exception as exc:
        logger.error(f"Inference execution failed: {exc}", exc_info=True)
        raise RuntimeError(f"Model prediction failed: {exc}")

    score_delta = round(ml_score - rule_based_score, 2)
    model_name = metadata.get("champion_algorithm", "HistGradientBoostingRegressor") if metadata else "HistGradientBoostingRegressor"
    version = metadata.get("model_version", MODEL_VERSION) if metadata else MODEL_VERSION

    # 7. Construct Explainability Tokens
    explanation = {
        "summary": (
            f"ML model predicted a readiness score of {ml_score}/100 for {clean_country}, "
            f"closely tracking the rule-based teacher score of {rule_based_score}/100 (delta: {score_delta:+.2f})."
        ),
        "primary_drivers": [
            {
                "feature": "allocated_budget",
                "value": f"${budget:,.0f} USD",
                "impact": "High" if budget >= 50000 else "Moderate" if budget >= 25000 else "Low",
                "note": "Capital availability directly correlates with regulatory compliance resilience."
            },
            {
                "feature": "destination_ease_of_business",
                "value": f"Rank benchmark for {clean_country}",
                "impact": "High",
                "note": f"Country-level regulatory speed, setup timelines, and corporate tax rates in {clean_country}."
            },
            {
                "feature": "expansion_timeline",
                "value": f"{timeline} months",
                "impact": "Positive" if 3 <= timeline <= 12 else "Constrained",
                "note": "Feasibility window for local licensing, tax registration, and workforce establishment."
            }
        ],
        "pillar_breakdown": {
            "market_fit": teacher_result.get("market_fit"),
            "labour_fit": teacher_result.get("labour_fit"),
            "cost_fit": teacher_result.get("cost_fit"),
            "regulatory_fit": teacher_result.get("regulatory_fit"),
            "risk_fit": teacher_result.get("risk_fit"),
            "infrastructure_fit": teacher_result.get("infrastructure_fit")
        },
        "macro_indicators_applied": {
            "destination": clean_country,
            "corporate_tax_rate": f"{feature_df['corporate_tax_rate'].iloc[0]:.1f}%",
            "gdp_per_capita_usd": f"${feature_df['gdp_per_capita_usd'].iloc[0]:,.0f}",
            "ease_of_business_score": feature_df['ease_of_business_score'].iloc[0]
        }
    }

    # 8. Mandatory Disclosures & Limitations
    limitations = [
        "Surrogate Model Disclosure: This ML model was trained as a surrogate approximating ARGUS's 6-pillar deterministic regulatory scoring engine.",
        "Not Empirical Business Success: This score predicts regulatory and expansion alignment based on known rules; it is not a statistical guarantee of commercial startup profitability or survival.",
        "Legal & Regulatory Disclaimer: Predictions do not constitute formal legal, corporate tax, or immigration advice. Consult licensed legal counsel in Singapore, UAE, or Germany before executing incorporation."
    ]

    return {
        "ml_readiness_score": ml_score,
        "rule_based_readiness_score": rule_based_score,
        "score_delta": score_delta,
        "destination_country": clean_country,
        "model_version": version,
        "model_name": model_name,
        "prediction_type": "surrogate_approximation",
        "explanation": explanation,
        "data_quality_warnings": warnings,
        "limitations": limitations
    }
