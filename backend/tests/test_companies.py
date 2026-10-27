"""
Tests for Company CRUD API routes.
"""

import uuid
from fastapi.testclient import TestClient


def test_create_and_get_company(client: TestClient):
    """
    Test creating a company and retrieving it by UUID.
    """
    payload = {
        "name": "ApexMetrics Global",
        "current_country": "India",
        "industry": "Software / SaaS",
        "business_scale": "11-50 employees",
        "expansion_objective": "Enter a new market",
    }

    # 1. Create company
    create_res = client.post("/api/v1/companies", json=payload)
    assert create_res.status_code == 201, create_res.text
    company_data = create_res.json()
    assert company_data["name"] == "ApexMetrics Global"
    assert company_data["current_country"] == "India"
    assert company_data["headquarters_country"] == "India"
    assert "id" in company_data
    company_id = company_data["id"]

    # 2. Retrieve by ID
    get_res = client.get(f"/api/v1/companies/{company_id}")
    assert get_res.status_code == 200
    fetched = get_res.json()
    assert fetched["id"] == company_id
    assert fetched["industry"] == "Software / SaaS"
    assert fetched["headquarters_country"] == "India"
    assert fetched["business_scale"] == "11-50 employees"


def test_list_companies(client: TestClient):
    """
    Test listing multiple companies.
    """
    client.post(
        "/api/v1/companies",
        json={
            "name": "Company Alpha",
            "current_country": "Singapore",
            "industry": "FinTech",
        },
    )
    client.post(
        "/api/v1/companies",
        json={
            "name": "Company Beta",
            "current_country": "Germany",
            "industry": "Logistics",
        },
    )

    res = client.get("/api/v1/companies?limit=10")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) >= 2


def test_get_nonexistent_company(client: TestClient):
    """
    Querying a nonexistent company UUID should return 404.
    """
    random_id = str(uuid.uuid4())
    res = client.get(f"/api/v1/companies/{random_id}")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()
