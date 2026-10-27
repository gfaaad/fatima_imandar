"""
Unit & Integration Tests for World Bank Economic Indicators API.
All World Bank external API requests are mocked.
"""

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
import httpx

from app.main import app
from app.services.economic_service import _economic_cache

client = TestClient(app)


def setup_function():
    _economic_cache.clear()


def test_missing_country_economic_returns_422():
    """Verify missing country parameter produces 422."""
    response = client.get("/api/v1/economic/indicators")
    assert response.status_code == 422


def test_get_country_indicators_mocked():
    """Verify World Bank indicator parsing and value formatting."""
    mock_wb_page = [
        {"page": 1, "pages": 1, "per_page": 10, "total": 1},
        [
            {
                "indicator": {"id": "NY.GDP.MKTP.CD", "value": "GDP (current US$)"},
                "country": {"id": "SG", "value": "Singapore"},
                "countryiso3code": "SGP",
                "date": "2024",
                "value": 525000000000.0,
            }
        ],
    ]

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_wb_page,
        request=httpx.Request("GET", "https://api.worldbank.org/v2/country/SG/indicator/NY.GDP.MKTP.CD"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/economic/indicators?country=SG")
        assert response.status_code == 200
        data = response.json()

        assert data["country_code"] == "SG"
        assert data["country_name"] == "Singapore"
        assert "gdp" in data["indicators"]

        gdp_item = data["indicators"]["gdp"]
        assert gdp_item["year"] == "2024"
        assert gdp_item["value"] == 525000000000.0
        assert "Billion" in gdp_item["formatted_value"]


def test_economic_indicators_missing_years_handled():
    """Verify that when World Bank has no data points for an indicator, it returns N/A gracefully."""
    mock_wb_empty = [
        {"page": 1, "pages": 1, "per_page": 10, "total": 0},
        [],
    ]

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_wb_empty,
        request=httpx.Request("GET", "https://api.worldbank.org/v2/country/DE/indicator/NY.GDP.MKTP.CD"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/economic/indicators?country=DE")
        assert response.status_code == 200
        data = response.json()
        gdp_item = data["indicators"]["gdp"]
        assert gdp_item["value"] is None
        assert gdp_item["formatted_value"] == "N/A"


def test_economic_compare_multiple_countries():
    """Verify multi-country side-by-side comparison endpoint."""
    mock_wb_data = [
        {"page": 1, "pages": 1, "per_page": 10, "total": 1},
        [{"date": "2024", "value": 100000000000.0}],
    ]

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_wb_data,
        request=httpx.Request("GET", "https://api.worldbank.org/v2/"),
    )

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/economic/compare?countries=SG,AE,DE")
        assert response.status_code == 200
        data = response.json()
        assert "SG" in data["countries"]
        assert "AE" in data["countries"]
        assert "DE" in data["countries"]
        assert "source" in data
