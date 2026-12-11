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
    assert "Overpass servers were unavailable" in data["notice"]


# ---------------------------------------------------------------------------
# Place resolution, industry matching and provider resilience
# ---------------------------------------------------------------------------

def _overpass(elements):
    return httpx.Response(200, json={"elements": elements}, request=httpx.Request("POST", "https://overpass-api.de"))


def _photon(features, status=200):
    return httpx.Response(status, json={"features": features}, request=httpx.Request("GET", "https://photon.komoot.io"))


def _place(name, code, lat, lng, kind="city"):
    return {"properties": {"name": name, "countrycode": code, "osm_value": kind},
            "geometry": {"coordinates": [lng, lat]}}


def test_city_outside_the_presets_is_geocoded_not_replaced():
    """Regression: Stuttgart used to show Munich's businesses labelled as Stuttgart."""
    hit = _photon([_place("Stuttgart", "US", 34.5, -91.55), _place("Stuttgart", "DE", 48.7784, 9.18)])
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=hit), \
         patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=_overpass([])):
        data = client.get("/api/v1/competitors/search?country=DE&city=Stuttgart").json()
    assert data["search_center"] == {"lat": 48.7784, "lng": 9.18}
    assert data["search_area"] == "Stuttgart, Germany"


def test_city_in_another_country_or_unknown_is_refused():
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, return_value=_photon([_place("London", "GB", 51.5, -0.12)])):
        r = client.get("/api/v1/competitors/search?country=DE&city=London")
    assert r.status_code == 404 and r.json()["code"] == "place_not_found"
    assert client.get("/api/v1/competitors/search?country=Atlantis").status_code == 404


def test_coordinates_are_validated():
    assert client.get("/api/v1/competitors/search?country=SG&lat=99&lng=10").status_code == 422
    assert client.get("/api/v1/competitors/search?country=SG&lat=1.3").status_code == 422


def test_industry_matching_uses_whole_words():
    from app.services.industry_taxonomy import matches_industry, profile_for
    it_firm = {"office": "it"}
    assert matches_industry(it_firm, "Foo GmbH", "Software / SaaS")
    for other in ("Retail", "Food / Hospitality", "Healthcare", "Logistics"):
        assert not matches_industry(it_firm, "Foo GmbH", other), other
    assert not matches_industry({"office": "company"}, "Emirates Airlines Dubai", "AI / Software")
    assert matches_industry({"office": "company"}, "Gulf AI", "Software / SaaS")
    assert matches_industry({"shop": "clothes"}, "Zara", "Retail")
    assert profile_for("FinTech").key == "fintech"
    assert profile_for("E-commerce").key == "ecommerce"
    assert profile_for("Consulting / Professional Services").key == "consulting"


def test_query_uses_the_tags_of_the_industry():
    from app.services.industry_taxonomy import profile_for
    from app.services.osm_service import build_overpass_query
    q = build_overpass_query(profile_for("Healthcare"), (1.0, 2.0, 3.0, 4.0))
    assert "hospital" in q and 'nwr["healthcare"]' in q
    assert '"];drop' not in build_overpass_query(profile_for('x"];drop'), (1.0, 2.0, 3.0, 4.0))


def test_html_error_page_with_status_200_moves_to_the_next_server():
    """An Overpass server with a broken database answers 200 with HTML."""
    html = httpx.Response(200, text="<html>runtime error</html>", request=httpx.Request("POST", "https://x"))
    ok = _overpass([{"type": "node", "id": 1, "lat": 1.284, "lon": 103.859, "tags": {"name": "Acme IT", "office": "it"}}])
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, side_effect=[html, ok]) as post:
        data = client.get("/api/v1/competitors/search?country=SG&industry=Software").json()
    assert [r["name"] for r in data["results"]] == ["Acme IT"] and post.await_count == 2


def test_failed_servers_are_not_asked_again_immediately():
    down = httpx.Response(503, text="queue is full", request=httpx.Request("POST", "https://x"))
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=down) as post:
        client.get("/api/v1/competitors/search?country=SG")
        first = post.await_count
        client.get("/api/v1/competitors/search?country=DE")
    assert first == 4  # two servers, one retry each
    assert post.await_count == first


def test_cached_answer_keeps_its_original_retrieval_time():
    el = {"type": "node", "id": 1, "lat": 1.284, "lon": 103.859, "tags": {"name": "Acme IT", "office": "it"}}
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=_overpass([el])):
        first = client.get("/api/v1/competitors/search?country=SG").json()
        with patch("time.strftime", return_value="2099-01-01T00:00:00Z"):
            second = client.get("/api/v1/competitors/search?country=SG").json()
    assert not first["cached"] and second["cached"]
    assert second["retrieved_at"] == first["retrieved_at"]


def test_branches_are_kept_and_duplicates_removed():
    def bank(i, lat):
        return {"type": "node", "id": i, "lat": lat, "lon": 103.859, "tags": {"name": "DBS", "amenity": "bank"}}
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock,
               return_value=_overpass([bank(1, 1.2840), bank(2, 1.28401), bank(3, 1.2940)])):
        data = client.get("/api/v1/competitors/search?country=SG&industry=FinTech").json()
    assert data["total_found"] == 2
    assert data["analytics"]["industry_matched"] == 2


def test_density_of_a_capped_nearest_sample_is_measured_where_it_is_complete():
    from types import SimpleNamespace
    from app.services.geo_analytics import compute_competitor_analytics
    near = [SimpleNamespace(latitude=0.001 * i, longitude=0.0, category="x", industry_match=True) for i in range(1, 10)]
    a = compute_competitor_analytics(near, 0.0, 0.0, 4000, truncated=True, complete_radius_km=1.0)
    assert a["density_radius_km"] == 1.0 and a["search_area_km2"] == 3.14
    assert a["density_per_km2"] == round(8 / 3.14159265, 3)  # 8 of 9 lie within 1 km
    assert not a["density_is_lower_bound"] and a["cells_without_mapped_businesses"] == []
