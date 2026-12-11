"""
Feature Engineering, Macroeconomic Enrichement, and Surrogate Dataset Generation.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import numpy as np
import pandas as pd

from app.ml.config import (
    ALL_FEATURE_COLUMNS,
    CANONICAL_COUNTRIES,
    COUNTRY_MACRO_BENCHMARKS,
    DERIVED_DATA_DIR,
    RANDOM_SEED,
    SUPPORTED_BUSINESS_MODELS,
    SUPPORTED_INDUSTRIES,
    TARGET_NAME,
)
from app.ml.target_builder import calculate_rule_based_teacher_score


def extract_features_from_dict(
    profile: Dict[str, Any],
    target_country_code: str,
    weights: Optional[Dict[str, float]] = None,
) -> pd.DataFrame:
    """
    Transforms a single profile dictionary into a single-row DataFrame
    conforming strictly to ALL_FEATURE_COLUMNS.
    """
    country_code = str(target_country_code).strip().upper()
    if country_code not in CANONICAL_COUNTRIES:
        country_code = "SG"

    norm_weights = weights or profile.get("factor_weights") or {
        "market": 20.0,
        "cost": 25.0,
        "labour": 25.0,
        "regulatory": 15.0,
        "risk": 5.0,
        "businessEnvironment": 10.0,
    }

    macro = COUNTRY_MACRO_BENCHMARKS.get(country_code, COUNTRY_MACRO_BENCHMARKS["SG"])

    def num(key: str, default: float) -> float:
        # Only a missing value gets the default: 0 revenue or 0 foreign hires are real answers.
        value = profile.get(key)
        return float(default if value is None else value)

    # Build feature row
    row = {
        "expansion_budget_usd": num("expansion_budget_usd", 60000.0),
        "current_employees": int(num("current_employees", 10)),
        "annual_revenue_usd": num("annual_revenue_usd", 200000.0),
        "total_foreign_workers": int(num("total_foreign_workers", 2)),
        "total_local_workers": int(num("total_local_workers", 2)),
        "timeline_months": int(num("timeline_months", 6)),
        "weights_market": float(norm_weights.get("market", 20.0)),
        "weights_cost": float(norm_weights.get("cost", 25.0)),
        "weights_labour": float(norm_weights.get("labour", 25.0)),
        "weights_regulatory": float(norm_weights.get("regulatory", 15.0)),
        "weights_risk": float(norm_weights.get("risk", 5.0)),
        "weights_business_environment": float(norm_weights.get("businessEnvironment", 10.0)),
        "gdp_per_capita_usd": float(macro["gdp_per_capita_usd"]),
        "corporate_tax_rate": float(macro["corporate_tax_rate"]),
        "ease_of_business_score": float(macro["ease_of_business_score"]),
        "industry": str(profile.get("industry", "Software / SaaS")),
        "business_model": str(profile.get("business_model", "B2B")),
        "company_size": str(profile.get("company_size") or "11-50 employees"),
        "target_country_code": country_code,
        "primary_objective": str(profile.get("primary_objective", "Enter a new market")),
        "dominant_work_mode": str(profile.get("dominant_work_mode") or "Hybrid"),
    }

    df = pd.DataFrame([row])
    # Ensure correct column ordering
    return df[ALL_FEATURE_COLUMNS]


def generate_surrogate_training_dataset(
    n_samples: int = 1500,
    random_seed: int = RANDOM_SEED,
    output_path: Optional[Path] = None,
) -> pd.DataFrame:
    """
    Generates a realistic, comprehensive synthetic cohort of startup expansion profiles,
    evaluating each against the ARGUS rule-based teacher to produce ground-truth surrogate scores.
    """
    rng = np.random.default_rng(random_seed)

    countries = list(CANONICAL_COUNTRIES.keys())
    industries = SUPPORTED_INDUSTRIES
    models = SUPPORTED_BUSINESS_MODELS
    sizes = ["1-10 employees", "11-50 employees", "51-200 employees", "201-500 employees"]
    objectives = [
        "Enter a new market",
        "Open sales office",
        "Open development centre",
        "Hire employees",
        "Regional headquarters",
    ]
    work_modes = ["On-site", "Hybrid", "Remote"]

    records = []

    for _ in range(n_samples):
        country = str(rng.choice(countries))
        ind = str(rng.choice(industries))
        b_model = str(rng.choice(models))
        size = str(rng.choice(sizes))
        obj = str(rng.choice(objectives))
        w_mode = str(rng.choice(work_modes))

        # Log-normally distributed budget between ~$15k and ~$600k USD
        budget_usd = round(float(np.exp(rng.normal(loc=11.0, scale=0.75))), -2)
        budget_usd = max(10000.0, min(1200000.0, budget_usd))

        # Headcount correlated with size
        if "1-10" in size:
            emp = int(rng.integers(2, 10))
        elif "11-50" in size:
            emp = int(rng.integers(11, 50))
        elif "51-200" in size:
            emp = int(rng.integers(51, 200))
        else:
            emp = int(rng.integers(201, 500))

        # Revenue loosely proportional to employees
        rev_per_emp = float(rng.uniform(30000.0, 90000.0))
        revenue_usd = round(emp * rev_per_emp, -2)

        # Foreign vs Local workforce distribution
        tot_foreign = int(rng.integers(0, min(18, max(1, emp // 2))))
        tot_local = int(rng.integers(1, min(25, max(2, emp // 2))))

        timeline = int(rng.choice([3, 6, 9, 12]))

        # Parametric factor weights with slight variance around baseline
        w_market = float(np.clip(rng.normal(20.0, 3.0), 10.0, 35.0))
        w_cost = float(np.clip(rng.normal(25.0, 4.0), 15.0, 40.0))
        w_labour = float(np.clip(rng.normal(25.0, 4.0), 15.0, 40.0))
        w_reg = float(np.clip(rng.normal(15.0, 2.5), 5.0, 25.0))
        w_risk = float(np.clip(rng.normal(5.0, 1.5), 2.0, 15.0))
        w_biz = float(np.clip(rng.normal(10.0, 2.0), 5.0, 20.0))

        weights = {
            "market": w_market,
            "cost": w_cost,
            "labour": w_labour,
            "regulatory": w_reg,
            "risk": w_risk,
            "businessEnvironment": w_biz,
        }

        profile_dict = {
            "industry": ind,
            "business_model": b_model,
            "company_size": size,
            "expansion_budget_usd": budget_usd,
            "current_employees": emp,
            "annual_revenue_usd": revenue_usd,
            "total_foreign_workers": tot_foreign,
            "total_local_workers": tot_local,
            "timeline_months": timeline,
            "primary_objective": obj,
            "dominant_work_mode": w_mode,
            "target_country_code": country,
        }

        # Calculate ground truth teacher score
        teacher_result = calculate_rule_based_teacher_score(profile_dict, country, weights)
        score = teacher_result["readiness_score"]

        # Macro indicators
        macro = COUNTRY_MACRO_BENCHMARKS[country]

        row = {
            "expansion_budget_usd": budget_usd,
            "current_employees": emp,
            "annual_revenue_usd": revenue_usd,
            "total_foreign_workers": tot_foreign,
            "total_local_workers": tot_local,
            "timeline_months": timeline,
            "weights_market": w_market,
            "weights_cost": w_cost,
            "weights_labour": w_labour,
            "weights_regulatory": w_reg,
            "weights_risk": w_risk,
            "weights_business_environment": w_biz,
            "gdp_per_capita_usd": macro["gdp_per_capita_usd"],
            "corporate_tax_rate": macro["corporate_tax_rate"],
            "ease_of_business_score": macro["ease_of_business_score"],
            "industry": ind,
            "business_model": b_model,
            "company_size": size,
            "target_country_code": country,
            "primary_objective": obj,
            "dominant_work_mode": w_mode,
            TARGET_NAME: score,
        }
        records.append(row)

    df = pd.DataFrame(records)

    target_file = output_path or (DERIVED_DATA_DIR / "surrogate_expansion_training_data.csv")
    target_file.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target_file, index=False)

    return df
