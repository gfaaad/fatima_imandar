"""API route-level tests for the ARGUS Machine Learning Endpoints.

Tests:
- POST /api/v1/ml/readiness-prediction (200 OK with valid startup profile)
- POST /api/v1/ml/readiness-prediction (400 Bad Request on unsupported country)
- POST /api/v1/ml/readiness-prediction (422 Unprocessable Entity on invalid types)
- GET  /api/v1/ml/model-info (200 OK with metadata and parameters)
- GET  /api/v1/ml/dataset-audit (200 OK with discovery scan results)
"""

import pytest
from fastapi.testclient import TestClient


def test_predict_ml_readiness_success(client: TestClient):
    """Test successful readiness score prediction via POST /api/v1/ml/readiness-prediction."""
    payload = {
        "country": "SG",
        "industry": "FinTech",
        "business_model": "B2B",
        "team_size": 12,
        "annual_revenue": 300000.0,
        "budget": 70000.0,
        "timeline_months": 6,
        "strategic_goals": "market_expansion",
    }
    response = client.post("/api/v1/ml/readiness-prediction", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert "ml_readiness_score" in data
    assert "rule_based_readiness_score" in data
    assert "score_delta" in data
    assert data["destination_country"] == "SG"
    assert data["model_name"] == "HistGradientBoostingRegressor"
    assert data["prediction_type"] == "surrogate_approximation"
    assert 0.0 <= data["ml_readiness_score"] <= 100.0
    assert 0.0 <= data["rule_based_readiness_score"] <= 100.0

    # Verify explainability structure
    assert "explanation" in data
    assert "primary_drivers" in data["explanation"]
    assert "limitations" in data
    assert len(data["limitations"]) > 0


def test_predict_ml_readiness_all_supported_countries(client: TestClient):
    """Verify endpoint works across all canonical jurisdictions (SG, AE, DE)."""
    for country in ["SG", "AE", "DE"]:
        payload = {
            "country": country,
            "industry": "Software / SaaS",
            "business_model": "B2B",
            "team_size": 8,
            "annual_revenue": 150000.0,
            "budget": 50000.0,
            "timeline_months": 6,
        }
        res = client.post("/api/v1/ml/readiness-prediction", json=payload)
        assert res.status_code == 200
        assert res.json()["destination_country"] == country


def test_predict_ml_readiness_unsupported_country(client: TestClient):
    """Verify 400 Bad Request when user provides an unsupported country."""
    payload = {
        "country": "JP",
        "industry": "FinTech",
        "business_model": "B2B",
        "team_size": 5,
        "annual_revenue": 100000.0,
        "budget": 50000.0,
        "timeline_months": 6,
    }
    response = client.post("/api/v1/ml/readiness-prediction", json=payload)
    assert response.status_code == 400
    assert "Unsupported destination country" in response.json()["detail"]


def test_predict_ml_readiness_validation_error(client: TestClient):
    """Verify 422 Unprocessable Entity when payload violates schema constraints."""
    # Invalid: team_size cannot be negative
    payload = {
        "country": "SG",
        "team_size": -5,
        "budget": 50000.0,
    }
    response = client.post("/api/v1/ml/readiness-prediction", json=payload)
    assert response.status_code == 422


def test_get_model_info_success(client: TestClient):
    """Verify GET /api/v1/ml/model-info returns active model metadata."""
    response = client.get("/api/v1/ml/model-info")
    assert response.status_code == 200
    data = response.json()
    assert data["model_name"] == "HistGradientBoostingRegressor"
    assert data["model_version"] == "1.0.0"
    assert len(data["features"]) > 0
    assert data["training_samples"] > 0
    assert "disclaimer" in data


def test_get_dataset_audit_success(client: TestClient):
    """Verify GET /api/v1/ml/dataset-audit returns dataset discovery status."""
    response = client.get("/api/v1/ml/dataset-audit")
    assert response.status_code == 200
    data = response.json()
    assert "datasets_detected" in data
    assert "country_coverage" in data
    assert "recommendations" in data
