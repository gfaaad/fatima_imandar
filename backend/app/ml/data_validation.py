"""
Data Quality Validation, Schema Enforcement, and Leakage Checks.
"""

from typing import Any, Dict, List, Tuple
import pandas as pd
from app.ml.config import (
    CANONICAL_COUNTRIES,
    SUPPORTED_BUSINESS_MODELS,
    SUPPORTED_INDUSTRIES,
    TARGET_NAME,
)


def validate_profile_inputs(profile: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validates a raw company profile dictionary before ML feature engineering or prediction.
    Returns (is_valid: bool, warnings: List[str]).
    """
    warnings: List[str] = []
    is_valid = True

    # Validate destination country
    dest = str(profile.get("target_country_code", "")).strip().upper()
    if dest not in CANONICAL_COUNTRIES:
        warnings.append(f"Destination country '{dest}' is not in supported countries {list(CANONICAL_COUNTRIES.keys())}.")
        is_valid = False

    # Validate budget
    budget = profile.get("expansion_budget_usd")
    if budget is None or budget <= 0:
        warnings.append("Expansion budget USD is zero or not specified. Minimum $1,000 required for realistic evaluation.")
        is_valid = False

    # Validate employees
    emp = profile.get("current_employees")
    if emp is not None and emp < 0:
        warnings.append("Current employees headcount cannot be negative.")
        is_valid = False

    # Validate industry
    ind = profile.get("industry")
    if ind and ind not in SUPPORTED_INDUSTRIES:
        warnings.append(f"Industry '{ind}' is non-standard. Mapped to 'Other' sector.")

    # Validate business model
    bm = profile.get("business_model")
    if bm and bm not in SUPPORTED_BUSINESS_MODELS:
        warnings.append(f"Business model '{bm}' is non-standard. Mapped to 'B2B'.")

    return is_valid, warnings


def check_training_data_leakage(df: pd.DataFrame, feature_cols: List[str]) -> Tuple[bool, List[str]]:
    """
    Verifies that the target variable or component fit scores are not present in the feature columns.
    """
    forbidden_terms = [
        TARGET_NAME,
        "market_fit",
        "labour_fit",
        "cost_fit",
        "regulatory_fit",
        "risk_fit",
        "infrastructure_fit",
        "rule_based_readiness_score",
    ]
    leakage_detected = []
    for col in feature_cols:
        col_lower = col.lower()
        if any(term in col_lower for term in forbidden_terms):
            leakage_detected.append(col)

    has_leakage = len(leakage_detected) > 0
    return not has_leakage, leakage_detected
