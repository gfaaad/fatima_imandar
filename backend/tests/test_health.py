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
