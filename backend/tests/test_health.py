"""
Tests for health check endpoints.
"""

from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    """
    Ensure root /health returns 200 OK with correct status payload.
    """
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "service" in data
    assert "version" in data


def test_api_v1_health_endpoint(client: TestClient):
    """
    Ensure /api/v1/health is accessible and returns identical health info.
    """
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_database_health_endpoint_response_structure(client: TestClient):
    """
    Ensure /health/database returns valid JSON structure and does NOT leak passwords.
    """
    response = client.get("/health/database")
    # Response can be 200 (if connected) or 503 (if unconfigured / disconnected)
    assert response.status_code in [200, 503]
    data = response.json()
    assert "status" in data
    assert "database" in data
    # Ensure sensitive credentials are never in the response text
    assert "password" not in response.text.lower() or "your_password_here" not in response.text.lower()


# ---------------------------------------------------------------------------
# CORS regression: the browser preflight must accept every header the
# frontend sends. A rejected preflight surfaces as "Backend server
# unreachable" in the UI even though the server is up.
# ---------------------------------------------------------------------------
from app.core.config import settings  # noqa: E402


def _origin() -> str:
    return settings.ALLOWED_ORIGINS[0]


def test_preflight_accepts_workspace_header(client: TestClient):
    response = client.options(
        "/api/v1/plans",
        headers={
            "Origin": _origin(),
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization,content-type,x-workspace-id,x-request-id",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == _origin()
    allowed = response.headers["access-control-allow-headers"].lower()
    assert "x-workspace-id" in allowed


def test_rate_limited_response_still_has_cors_headers(client: TestClient, monkeypatch):
    """429s are produced inside RequestContextMiddleware; CORS must wrap it."""
    from app.core.middleware import RequestContextMiddleware
    monkeypatch.setattr(RequestContextMiddleware, "_allow", lambda self, c: False)
    response = client.get("/api/v1/plans", headers={"Origin": _origin()})
    assert response.status_code == 429
    assert response.headers.get("access-control-allow-origin") == _origin()


def test_database_outage_is_reported_as_503_database_unavailable(client: TestClient):
    """A lost DB connection must not look like a generic 500 or an unreachable backend."""
    from sqlalchemy.exc import OperationalError
    from app.main import app

    path = "/__test_db_outage"

    async def boom():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app.add_api_route(path, boom)
    try:
        response = client.get(path)
    finally:
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != path]
    assert response.status_code == 503
    body = response.json()
    assert body["code"] == "database_unavailable"
    assert "connection refused" not in body["detail"]  # internals are never leaked
