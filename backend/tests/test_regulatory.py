"""Unit and route-level tests for the ARGUS Regulatory RAG Knowledge Assistant."""

from fastapi.testclient import TestClient

from app.services import rag_service, regulatory_monitor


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
    assert {"SG", "AE", "DE"} <= set(data["supported_countries"])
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
        "country_code": "FR",
        "top_k": 3,
    }
    response = client.post("/api/v1/regulatory/query", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["country_code"] == "FR"
    assert data["mode"] == "unsupported"
    assert data["chunks"] == []
    assert data["notice"]


def test_query_regulatory_validation_error(client: TestClient):
    """Verify 422 Unprocessable Entity when query string is too short or missing."""
    payload = {
        "query": "",
        "country_code": "SG",
    }
    response = client.post("/api/v1/regulatory/query", json=payload)
    assert response.status_code == 422


def test_page_heading_stays_with_its_first_section():
    body = "Table of contents\nCorporate Income Tax Act\n§ 23\nTax rate\nThe tax is 15 percent."
    sections = rag_service.split_sections(body, "Corporate Income Tax Act")
    assert sections == [("Corporate Income Tax Act, § 23", body)]


def test_charset_declared_only_in_the_page_is_honoured():
    page = '<html><head><meta charset="iso-8859-1"></head><body><p>Körperschaftsteuer § 23</p></body></html>'
    assert regulatory_monitor.extract_text(page.encode("iso-8859-1")) == "Körperschaftsteuer § 23"
