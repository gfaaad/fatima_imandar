"""Unit and route-level tests for the ARGUS Regulatory RAG Knowledge Assistant."""

import pytest
from fastapi.testclient import TestClient


def test_query_regulatory_singapore(client: TestClient):
    """Verify statutory document retrieval and grounded answer for Singapore."""
    payload = {
        "query": "What is the corporate tax rate in Singapore?",
        "country_code": "SG",
        "top_k": 3,
    }
    response = client.post("/api/v1/regulatory/query", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["country_code"] == "SG"
    assert data["mode"] in ["retrieval_only", "retrieval_augmented"]
    assert "answer" in data and len(data["answer"]) > 0
    assert "disclaimer" in data and "legal" in data["disclaimer"].lower()
    assert data["supported_countries"] == ["SG"]
    assert len(data["chunks"]) > 0

    first_chunk = data["chunks"][0]
    assert "source" in first_chunk
    assert "section" in first_chunk
    assert "text" in first_chunk
    assert "similarity" in first_chunk


def test_query_regulatory_unsupported_country_advisory(client: TestClient):
    """Verify clear disclosure and advisory when querying jurisdictions without indexed statutory guides."""
    payload = {
        "query": "What are the commercial registration requirements?",
        "country_code": "DE",
        "top_k": 3,
    }
    response = client.post("/api/v1/regulatory/query", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["country_code"] == "DE"
    assert "notice" in data and data["notice"] is not None
    assert "DE" in data["notice"] or "Germany" in data["answer"]


def test_query_regulatory_validation_error(client: TestClient):
    """Verify 422 Unprocessable Entity when query string is too short or missing."""
    payload = {
        "query": "",
        "country_code": "SG",
    }
    response = client.post("/api/v1/regulatory/query", json=payload)
    assert response.status_code == 422
