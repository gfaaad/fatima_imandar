"""Regression tests for defects found in the December 2026 integration audit."""

import io
import uuid
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.core.config import settings

BASE = {"country": "DE", "industry": "FinTech", "business_model": "B2B", "team_size": 24, "annual_revenue": 450000,
        "budget": 240000, "timeline_months": 12}


def test_model_info_reports_the_stored_metrics(client):
    info = client.get("/api/v1/ml/model-info").json()
    assert info["test_metrics"] == {"mae": 1.0788, "rmse": 1.4141, "r2_score": 0.9237}
    assert info["model_name"] == "HistGradientBoostingRegressor"


def test_planned_workforce_reaches_the_model(client):
    default = client.post("/api/v1/ml/readiness-prediction", json=BASE).json()
    planned = client.post("/api/v1/ml/readiness-prediction",
                          json={**BASE, "total_foreign_workers": 12, "total_local_workers": 8}).json()
    assert planned["ml_readiness_score"] != default["ml_readiness_score"]
    assert any("assumes 2 foreign" in w for w in default["data_quality_warnings"])
    assert not any("assumes 2 foreign" in w for w in planned["data_quality_warnings"])


def test_zero_is_a_value_not_a_missing_field():
    from app.ml.feature_engineering import extract_features_from_dict
    row = extract_features_from_dict({"annual_revenue_usd": 0, "total_foreign_workers": 0}, "SG").iloc[0]
    assert row["annual_revenue_usd"] == 0 and row["total_foreign_workers"] == 0
    assert row["total_local_workers"] == 2  # really missing


@pytest.mark.parametrize("method,path,body", [
    ("post", "/api/v1/regulatory/query", {"query": "corporate tax rate", "country_code": "SG"}),
    ("get", "/api/v1/competitors/search?country=SG", None),
    ("post", "/api/v1/ml/dataset-audit/refresh", None),
])
def test_routes_that_spend_quota_need_a_session(client, method, path, body):
    with patch.object(settings, "SUPABASE_URL", "https://example.supabase.co"):
        r = client.request(method, path, json=body)
        bad = client.request(method, path, json=body, headers={"Authorization": "Bearer nonsense"})
    assert r.status_code == 401 and bad.status_code == 401


def test_risk_refuses_a_country_name(client):
    r = client.post(f"/api/v1/plans/{uuid.uuid4()}/risk?country=Germany")
    assert r.status_code == 422  # used to be truncated to "GE" (Georgia)


def _indicator(value):
    return SimpleNamespace(indicator_name="GDP (current US$)", formatted_value=str(value), value=value, year="2025")


def test_report_compares_countries_and_states_only_what_is_stored():
    from app.services.report_service import comparison_rows, evidence_summary
    sim = lambda p50, p: {"assumptions": {"currency": "USD"}, "results": {"p50": p50, "probability_within_budget": p}}  # noqa: E731
    evidence = {
        "countries": ["SG", "DE", "AE"],
        "indicators": {"SG": SimpleNamespace(indicators={"gdp": _indicator(600)})},
        "risks": {"SG": {"overall_score": 24.3, "overall_band": "low"}, "DE": {"overall_score": 30.9, "overall_band": "moderate"}},
        "sims": {"SG": sim(200, 0.8), "DE": sim(150, 0.9)},
        "sources": [],
    }
    rows = comparison_rows(evidence)
    assert rows[0] == ["Measure", "Singapore", "Germany", "United Arab Emirates"]
    assert rows[1] == ["GDP (current US$) (World Bank)", "600 (2025)", "Unavailable", "Unavailable"]
    assert rows[-2][3] == "Not assessed" and rows[-1][3] == "Not simulated"
    summary = " ".join(evidence_summary(evidence))
    assert "Singapore has the lowest assessed risk" in summary
    assert "Germany has the lowest median simulated first-year cost" in summary
    assert "Run the risk assessment and cost simulation for United Arab Emirates" in summary


def test_csv_neutralises_spreadsheet_formulas():
    from app.services.report_service import _SafeWriter
    buf = io.StringIO()
    _SafeWriter(buf).writerow(["=HYPERLINK(1)", "@x", -5, "plain"])
    assert buf.getvalue().strip() == "'=HYPERLINK(1),'@x,-5,plain"
