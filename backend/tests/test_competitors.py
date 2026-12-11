"""
Unit & Integration Tests for Competitor Search API.
All external provider calls (Google Places, OpenStreetMap) are strictly mocked.
"""

from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
import httpx

from app.main import app
from app.services.places_service import _places_cache
from app.services.osm_service import _osm_cache

client = TestClient(app)


def setup_function():
    _places_cache.clear()
    _osm_cache.clear()


def test_missing_country_parameter_returns_422():
    """Verify query validation fails when country is omitted."""
    response = client.get("/api/v1/competitors/search")
    assert response.status_code == 422


def test_missing_google_api_key_returns_400():
    """Verify provider=google returns 400 when key is not configured."""
    with patch("app.core.config.settings.GOOGLE_PLACES_API_KEY", ""):
        response = client.get("/api/v1/competitors/search?country=SG&provider=google")
        assert response.status_code == 400
        assert "Google Places API key is not configured" in response.json()["detail"]


def test_google_places_successful_search_mocked():
    """Verify successful Google Places Text Search (New) response parsing."""
    mock_places_response = {
        "places": [
            {
                "id": "places/ChIJ12345",
                "displayName": {"text": "Apex Cloud Technologies Pte Ltd", "languageCode": "en"},
                "formattedAddress": "10 Collyer Quay, #10-01 Ocean Financial Centre, Singapore 049315",
                "location": {"latitude": 1.2835, "longitude": 103.8522},
                "primaryType": "software_company",
                "primaryTypeDisplayName": {"text": "Software Company", "languageCode": "en"},
                "websiteUri": "https://apexcloud.example.sg",
                "googleMapsUri": "https://maps.google.com/?cid=12345",
            }
        ]
    }

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_places_response,
        request=httpx.Request("POST", "https://places.googleapis.com/v1/places:searchText"),
    )

    with patch("app.core.config.settings.GOOGLE_PLACES_API_KEY", "AIzaSyTestMockKey123"), \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):

        response = client.get("/api/v1/competitors/search?country=SG&city=Singapore&industry=SaaS&provider=google")
        assert response.status_code == 200
        data = response.json()

        assert data["total_found"] == 1
        assert data["provider"] == "Google Places"
        assert len(data["results"]) == 1

        first = data["results"][0]
        assert first["name"] == "Apex Cloud Technologies Pte Ltd"
        assert first["category"] == "Software Company"
        assert first["latitude"] == 1.2835
        assert first["longitude"] == 103.8522
        assert first["website_url"] == "https://apexcloud.example.sg"
        assert first["map_url"] == "https://maps.google.com/?cid=12345"
        assert first["distance_km"] is not None


def test_google_places_empty_results():
    """Verify empty search results return 200 with total_found: 0."""
    mock_resp = httpx.Response(
        status_code=200,
        json={"places": []},
        request=httpx.Request("POST", "https://places.googleapis.com/v1/places:searchText"),
    )

    with patch("app.core.config.settings.GOOGLE_PLACES_API_KEY", "AIzaSyTestMockKey123"), \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):

        response = client.get("/api/v1/competitors/search?country=DE&city=Munich&industry=Quantum&provider=google")
        assert response.status_code == 200
        data = response.json()
        assert data["total_found"] == 0
        assert data["results"] == []


def test_google_places_rate_limit_429():
    """Verify 429 from Google Places returns 429 Too Many Requests."""
    mock_resp = httpx.Response(
        status_code=429,
        text="Rate limit exceeded",
        request=httpx.Request("POST", "https://places.googleapis.com/v1/places:searchText"),
    )

    with patch("app.core.config.settings.GOOGLE_PLACES_API_KEY", "AIzaSyTestMockKey123"), \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):

        response = client.get("/api/v1/competitors/search?country=SG&provider=google")
        assert response.status_code == 429
        assert "limit exceeded" in response.json()["detail"].lower()


def test_google_places_timeout_returns_502():
    """Verify timeout when contacting Google Places returns 502 Bad Gateway."""
    with patch("app.core.config.settings.GOOGLE_PLACES_API_KEY", "AIzaSyTestMockKey123"), \
         patch("httpx.AsyncClient.post", side_effect=httpx.TimeoutException("Connection timed out")):

        response = client.get("/api/v1/competitors/search?country=SG&provider=google")
        assert response.status_code == 502
        assert "timed out" in response.json()["detail"].lower()


def test_osm_overpass_successful_search_mocked():
    """Verify OpenStreetMap Overpass search and parsing."""
    mock_osm_response = {
        "elements": [
            {
                "type": "node",
                "id": 987654,
                "lat": 1.2905,
                "lon": 103.8519,
                "tags": {
                    "name": "FinTech Hub Singapore",
                    "office": "it",
                    "addr:street": "North Bridge Road",
                    "addr:city": "Singapore",
                    "website": "https://fintechhub.sg",
                },
            }
        ]
    }

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_osm_response,
        request=httpx.Request("POST", "https://overpass-api.de/api/interpreter"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/competitors/search?country=SG&provider=osm&industry=FinTech")
        assert response.status_code == 200
        data = response.json()
        assert data["total_found"] == 1
        assert data["provider"] == "OpenStreetMap Overpass"

        res = data["results"][0]
        assert res["name"] == "FinTech Hub Singapore"
        assert res["category"] == "IT & Software"
        assert res["website_url"] == "https://fintechhub.sg"
        assert "openstreetmap.org/node/987654" in res["map_url"]
        assert res["distance_km"] is not None


def test_osm_overpass_empty_results():
    """Verify empty Overpass response returns 200 with 0 results."""
    mock_resp = httpx.Response(
        status_code=200,
        json={"elements": []},
        request=httpx.Request("POST", "https://overpass-api.de/api/interpreter"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/competitors/search?country=DE&city=Munich&industry=Biotech&provider=osm")
        assert response.status_code == 200
        data = response.json()
        assert data["total_found"] == 0
        assert data["results"] == []
        assert data["provider"] == "OpenStreetMap Overpass"


def test_osm_overpass_rate_limit_429():
    """Verify Overpass 429 returns HTTP 429."""
    mock_resp = httpx.Response(
        status_code=429,
        text="Rate limit exceeded",
        request=httpx.Request("POST", "https://overpass-api.de/api/interpreter"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp),          patch("app.services.osm_service._photon_elements", new_callable=AsyncMock, return_value=None):
        response = client.get("/api/v1/competitors/search?country=SG&provider=osm")
        assert response.status_code == 429
        assert "rate limit 429" in response.json()["detail"].lower()


def test_osm_overpass_timeout_returns_502():
    """Verify Overpass timeout across endpoints returns 502 Bad Gateway."""
    with patch("httpx.AsyncClient.post", side_effect=httpx.TimeoutException("Connection timed out")):
        response = client.get("/api/v1/competitors/search?country=SG&provider=osm")
        assert response.status_code == 502
        assert "unavailable" in response.json()["detail"].lower() or "load" in response.json()["detail"].lower()


def test_osm_overpass_filters_non_commercial():
    """Verify government offices and embassies are filtered out."""
    mock_osm_response = {
        "elements": [
            {
                "type": "node",
                "id": 111,
                "lat": 1.30,
                "lon": 103.85,
                "tags": {
                    "name": "Embassy of France",
                    "office": "diplomatic",
                },
            },
            {
                "type": "node",
                "id": 222,
                "lat": 1.31,
                "lon": 103.86,
                "tags": {
                    "name": "Ministry of National Development",
                    "office": "government",
                },
            },
            {
                "type": "node",
                "id": 333,
                "lat": 1.32,
                "lon": 103.87,
                "tags": {
                    "name": "Acme Software Pte Ltd",
                    "office": "it",
                },
            },
        ]
    }

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_osm_response,
        request=httpx.Request("POST", "https://overpass-api.de/api/interpreter"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/competitors/search?country=SG&provider=osm&industry=Software")
        assert response.status_code == 200
        data = response.json()
        assert data["total_found"] == 1
        assert data["results"][0]["name"] == "Acme Software Pte Ltd"


def test_osm_overpass_categories_and_amenity_mapping():
    """Verify coworking spaces, financial services, and manufacturing tag categorization."""
    mock_osm_response = {
        "elements": [
            {
                "type": "node",
                "id": 401,
                "lat": 1.30,
                "lon": 103.85,
                "tags": {
                    "name": "WeWork Marina One",
                    "amenity": "coworking_space",
                },
            },
            {
                "type": "node",
                "id": 402,
                "lat": 1.31,
                "lon": 103.85,
                "tags": {
                    "name": "Standard Chartered Corporate HQ",
                    "office": "financial",
                },
            },
            {
                "type": "node",
                "id": 403,
                "lat": 1.32,
                "lon": 103.85,
                "tags": {
                    "name": "Jurong Precision Manufacturing Plant",
                    "industrial": "manufacturing",
                },
            },
        ]
    }

    mock_resp = httpx.Response(
        status_code=200,
        json=mock_osm_response,
        request=httpx.Request("POST", "https://overpass-api.de/api/interpreter"),
    )

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        response = client.get("/api/v1/competitors/search?country=SG&provider=osm")
        assert response.status_code == 200
        data = response.json()
        assert data["total_found"] == 3
        names_to_cats = {r["name"]: r["category"] for r in data["results"]}
        assert names_to_cats["WeWork Marina One"] == "Coworking & Innovation Hub"
        assert names_to_cats["Standard Chartered Corporate HQ"] == "Financial Services"
        assert names_to_cats["Jurong Precision Manufacturing Plant"] == "Manufacturing & Industrial"



def test_osm_falls_back_to_photon_when_overpass_down():
    """All Overpass mirrors failing → Photon results, labelled as the fallback source."""
    bad = httpx.Response(status_code=502, text="busy", request=httpx.Request("POST", "https://overpass-api.de/api/interpreter"))
    photon = [{"type": "node", "id": 1, "lat": 1.2840, "lon": 103.8510,
               "tags": {"name": "Acme Software Pte Ltd", "office": "it", "addr:street": "Raffles Place"}}]
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=bad),          patch("app.services.osm_service._photon_elements", new_callable=AsyncMock, return_value=photon):
        response = client.get("/api/v1/competitors/search?country=SG&city=Singapore&industry=Software&provider=osm&radius=4000")
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["provider"].startswith("OpenStreetMap via Photon")
    assert data["results"][0]["name"] == "Acme Software Pte Ltd"
    assert "lower bound" in data["notice"]
