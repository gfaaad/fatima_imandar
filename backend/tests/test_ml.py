"""Unit tests for the ARGUS Machine Learning Readiness Score Pipeline.

Verifies:
- Dataset discovery, format inspection, and country normalization
- Rule-based teacher score calculation across SG, AE, and DE
- Feature extraction and schema conformity
- Leakage detection
- Continuous model prediction and structured response format
- Error handling on unsupported countries and out-of-distribution inputs
"""

import tempfile
from pathlib import Path
import pandas as pd
import pytest

from app.ml.config import (
    ALL_FEATURE_COLUMNS,
    CANONICAL_COUNTRIES,
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
)
from app.ml.data_loader import (
    detect_country_columns,
    inspect_tabular_file,
    normalize_country_code,
    scan_and_audit_datasets,
)
from app.ml.data_validation import (
    check_training_data_leakage,
    validate_profile_inputs,
)
from app.ml.feature_engineering import (
    extract_features_from_dict,
    generate_surrogate_training_dataset,
)
from app.ml.target_builder import calculate_rule_based_teacher_score
from app.ml.predict import predict_readiness
from app.ml.preprocessing import build_preprocessor_pipeline


def test_normalize_country_code():
    """Verify ISO-2 normalization across diverse casing, aliases, and ISO-3 codes."""
    assert normalize_country_code("Singapore") == "SG"
    assert normalize_country_code("sg") == "SG"
    assert normalize_country_code("SGP") == "SG"
    assert normalize_country_code("United Arab Emirates") == "AE"
    assert normalize_country_code("uae") == "AE"
    assert normalize_country_code("Dubai") == "AE"
    assert normalize_country_code("Germany") == "DE"
    assert normalize_country_code("DEU") == "DE"
    assert normalize_country_code("Deutschland") == "DE"
    assert normalize_country_code("France") is None
    assert normalize_country_code(None) is None


def test_detect_country_columns():
    """Verify detection of country-related column headers."""
    df = pd.DataFrame({
        "Company_Name": ["Acme"],
        "Target_Country": ["SG"],
        "Revenue": [100000],
        "Nation_Code": ["SG"],
    })
    cols = detect_country_columns(df)
    assert "Target_Country" in cols
    assert "Nation_Code" in cols
    assert "Revenue" not in cols


def test_inspect_tabular_file_with_temp_csv():
    """Verify inspection of tabular CSV files and country distribution detection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        csv_path = Path(tmpdir) / "test_data.csv"
        df = pd.DataFrame({
            "country": ["Singapore", "UAE", "Germany", "United States"],
            "ease_score": [86.2, 80.5, 79.7, 84.0],
            "tax_rate": [17.0, 9.0, 30.0, 21.0],
        })
        df.to_csv(csv_path, index=False)

        audit = inspect_tabular_file(csv_path)
        assert audit["status"] == "success"
        assert audit["rows"] == 4
        assert "country" in audit["detected_country_cols"]
        dist = audit["country_distribution"].get("country", {})
        assert dist.get("SG") == 1
        assert dist.get("AE") == 1
        assert dist.get("DE") == 1


def test_empirical_dataset_discovery_and_audit():
    """Verify scanning and auditing of actual datasets present in datasets/."""
    audit = scan_and_audit_datasets()
    assert audit["total_files_discovered"] > 0
    assert audit["total_records_discovered"] > 0
    assert audit["has_empirical_readiness_target"] is False
    assert "surrogate experiment" in audit["recommendation"].lower()


def test_rule_based_teacher_score_calculation():
    """Verify deterministic 6-pillar teacher scoring engine."""
    profile = {
        "expansion_budget_usd": 80000.0,

        "annual_revenue_usd": 300000.0,
        "current_employees": 12,
        "timeline_months": 6,
        "industry": "FinTech",
        "business_model": "B2B",
    }
    for country in ["SG", "AE", "DE"]:
        res = calculate_rule_based_teacher_score(profile, country)
        assert "readiness_score" in res
        score = res["readiness_score"]
        assert 0.0 <= score <= 100.0
        assert res["target_country_code"] == country
        # Verify sub-pillar presence
        assert "market_fit" in res
        assert "labour_fit" in res
        assert "cost_fit" in res
        assert "regulatory_fit" in res
        assert "risk_fit" in res
        assert "infrastructure_fit" in res


def test_teacher_score_budget_sensitivity():
    """Verify that an increased budget improves the cost feasibility score."""
    low_budget_profile = {
        "expansion_budget_usd": 15000.0,
        "annual_revenue_usd": 50000.0,
        "current_employees": 5,
        "timeline_months": 6,
    }
    high_budget_profile = {
        "expansion_budget_usd": 150000.0,
        "annual_revenue_usd": 500000.0,
        "current_employees": 5,
        "timeline_months": 6,
    }
    res_low = calculate_rule_based_teacher_score(low_budget_profile, "SG")
    res_high = calculate_rule_based_teacher_score(high_budget_profile, "SG")
    assert res_high["cost_fit"] >= res_low["cost_fit"]
    assert res_high["readiness_score"] >= res_low["readiness_score"]


def test_extract_features_schema_conformity():
    """Verify that extract_features_from_dict strictly outputs ALL_FEATURE_COLUMNS."""
    profile = {
        "budget": 75000.0,
        "team_size": 15,
        "annual_revenue": 400000.0,
        "industry": "Software / SaaS",
        "business_model": "B2B",
        "timeline_months": 8,
    }
    df = extract_features_from_dict(profile, "DE")
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1
    assert list(df.columns) == ALL_FEATURE_COLUMNS
    assert df["target_country_code"].iloc[0] == "DE"
    assert df["corporate_tax_rate"].iloc[0] == 30.0


def test_check_training_data_leakage():
    """Verify that data leakage check detects target variable in feature columns."""
    clean_cols = list(ALL_FEATURE_COLUMNS)
    is_clean, leak_warnings = check_training_data_leakage(pd.DataFrame(columns=clean_cols), clean_cols)
    assert is_clean is True
    assert len(leak_warnings) == 0

    leaky_cols = clean_cols + ["readiness_score"]
    is_leaky, leak_warnings = check_training_data_leakage(pd.DataFrame(columns=leaky_cols), leaky_cols)
    assert is_leaky is False
    assert any("readiness_score" in w for w in leak_warnings)


def test_predict_readiness_valid_request():
    """Verify end-to-end inference prediction and response structure."""
    profile = {
        "industry": "FinTech",
        "business_model": "B2B",
        "current_employees": 10,
        "annual_revenue_usd": 250000.0,
        "expansion_budget_usd": 60000.0,
        "timeline_months": 6,
    }
    prediction = predict_readiness(profile, "SG")

    assert "ml_readiness_score" in prediction
    assert "rule_based_readiness_score" in prediction
    assert "score_delta" in prediction
    assert "destination_country" in prediction
    assert "model_version" in prediction
    assert "explanation" in prediction
    assert "limitations" in prediction

    assert 0.0 <= prediction["ml_readiness_score"] <= 100.0
    assert 0.0 <= prediction["rule_based_readiness_score"] <= 100.0
    assert prediction["destination_country"] == "SG"
    assert prediction["prediction_type"] == "surrogate_approximation"
    assert any("Surrogate Model Disclosure" in lim for lim in prediction["limitations"])


def test_predict_readiness_unsupported_country():
    """Verify that unsupported country triggers a clear ValueError."""
    profile = {"expansion_budget_usd": 50000.0}
    with pytest.raises(ValueError, match="Unsupported destination country"):
        predict_readiness(profile, "JP")


def test_predict_readiness_warning_accumulation():
    """Verify that low budget and short timeline trigger actionable data quality warnings."""
    constrained_profile = {
        "expansion_budget_usd": 5000.0,  # Below $10,000 threshold
        "timeline_months": 1,           # Below 3 months threshold
    }
    res = predict_readiness(constrained_profile, "AE")
    warnings = res["data_quality_warnings"]
    assert any("budget is critically low" in w.lower() for w in warnings)
    assert any("expansion timeline" in w.lower() for w in warnings)
