"""
Unit & Integration Tests for Frankfurter Foreign Exchange (FX) API.
All Frankfurter API calls are mocked.
"""

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
import httpx

from app.main import app
from app.services.fx_service import _fx_cache

client = TestClient(app)


def setup_function():
    _fx_cache.clear()


def test_get_latest_fx_rates_with_aed_peg():
    """Verify live Frankfurter rates and calculated AED peg (1 USD = 3.6725 AED)."""
    mock_frankfurter_response = {
        "amount": 1.0,
        "base": "INR",
        "date": "2026-10-10",
        "rates": {
            "USD": 0.0120,
            "EUR": 0.0110,
            "SGD": 0.0160,
        },
    }

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_frankfurter_response,
        request=httpx.Request("GET", "https://api.frankfurter.dev/v1/latest?base=INR"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/fx/latest?base=INR")
        assert response.status_code == 200
        data = response.json()

        assert data["base"] == "INR"
        assert data["date"] == "2026-10-10"
        rates = data["rates"]
        assert rates["INR"] == 1.0
        assert rates["USD"] == 0.0120
        assert rates["SGD"] == 0.0160
        # Check that AED was pegged from USD (0.0120 * 3.6725 = 0.04407)
        assert "AED" in rates
        assert abs(rates["AED"] - (0.0120 * 3.6725)) < 0.0001


def test_convert_currency_inr_to_sgd():
    """Verify currency conversion calculation."""
    mock_frankfurter_response = {
        "amount": 1.0,
        "base": "INR",
        "date": "2026-10-10",
        "rates": {
            "SGD": 0.0160,
            "USD": 0.0120,
        },
    }

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_frankfurter_response,
        request=httpx.Request("GET", "https://api.frankfurter.dev/v1/latest?base=INR"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        payload = {
            "amount": 5000000,
            "from_currency": "INR",
            "to_currency": "SGD",
        }
        response = client.post("/api/v1/fx/convert", json=payload)
        assert response.status_code == 200
        data = response.json()

        assert data["source_currency"] == "INR"
        assert data["target_currency"] == "SGD"
        assert data["amount"] == 5000000
        assert data["converted_amount"] == 80000.0  # 5,000,000 * 0.0160
        assert data["rate"] == 0.0160
        assert "disclaimer" in data


def test_convert_currency_same_currency_identity():
    """Verify converting from currency to itself returns identical amount without external API call."""
    payload = {
        "amount": 100000,
        "from_currency": "USD",
        "to_currency": "USD",
    }
    response = client.post("/api/v1/fx/convert", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["converted_amount"] == 100000.0
    assert data["rate"] == 1.0


def test_frankfurter_error_fallback_handling():
    """Verify graceful fallback benchmarks when Frankfurter returns an error or is unreachable."""
    mock_resp = httpx.Response(
        status_code=500,
        text="Internal Server Error",
        request=httpx.Request("GET", "https://api.frankfurter.dev/v1/latest?base=INR"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/fx/latest?base=INR")
        assert response.status_code == 200
        data = response.json()
        assert "INR" in data["rates"]
        assert "SGD" in data["rates"]
        assert data["is_fallback"] is True
        assert "not current market rates" in data["source"]
