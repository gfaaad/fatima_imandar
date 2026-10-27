"""
Tests for ExpansionPlan CRUD API routes.
"""

import uuid
from fastapi.testclient import TestClient


def create_sample_company(client: TestClient) -> str:
    res = client.post(
        "/api/v1/companies",
        json={
            "name": "Apex Test Corp",
            "current_country": "India",
            "industry": "Software / SaaS",
            "business_model": "B2B",
            "expansion_budget_usd": 100000.0,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_create_and_get_plan(client: TestClient):
    """
    Test creating an expansion plan linked to a verified company.
    """
    company_id = create_sample_company(client)

    plan_payload = {
        "company_id": company_id,
        "name": "Singapore Expansion Plan",
        "target_country_code": "SG",
        "selected_countries": ["SG", "AE"],
        "objectives": ["Enter a new market", "Open sales office"],
        "priorities": {"marketFit": 25, "talentAvailability": 25},
        "factor_weights": {"market": 20, "cost": 25, "labour": 25},
        "cost_overrides": {"office_rent": 4500.0},
        "completed_checklist_ids": ["chk-1"],
    }

    create_res = client.post("/api/v1/plans", json=plan_payload)
    assert create_res.status_code == 201, create_res.text
    plan_data = create_res.json()
    assert plan_data["name"] == "Singapore Expansion Plan"
    assert plan_data["company_id"] == company_id
    assert plan_data["target_country_code"] == "SG"
    plan_id = plan_data["id"]

    # Retrieve plan
    get_res = client.get(f"/api/v1/plans/{plan_id}")
    assert get_res.status_code == 200
    fetched = get_res.json()
    assert fetched["id"] == plan_id
    assert fetched["cost_overrides"]["office_rent"] == 4500.0
    assert "workforce" in fetched
    assert isinstance(fetched["workforce"], list)


def test_create_plan_invalid_company(client: TestClient):
    """
    Attempting to create a plan for a nonexistent company must return 404.
    """
    random_company_id = str(uuid.uuid4())
    res = client.post(
        "/api/v1/plans",
        json={
            "company_id": random_company_id,
            "name": "Orphan Plan",
            "target_country_code": "SG",
        },
    )
    assert res.status_code == 404
    assert "does not exist" in res.json()["detail"].lower()


def test_list_plans_and_filter_by_company(client: TestClient):
    """
    Test listing plans with optional company_id filtering.
    """
    company_1 = create_sample_company(client)
    company_2 = create_sample_company(client)

    client.post(
        "/api/v1/plans",
        json={"company_id": company_1, "name": "Plan 1-A", "target_country_code": "SG"},
    )
    client.post(
        "/api/v1/plans",
        json={"company_id": company_1, "name": "Plan 1-B", "target_country_code": "AE"},
    )
    client.post(
        "/api/v1/plans",
        json={"company_id": company_2, "name": "Plan 2-A", "target_country_code": "DE"},
    )

    # Filter by company_1
    res1 = client.get(f"/api/v1/plans?company_id={company_1}")
    assert res1.status_code == 200
    plans1 = res1.json()
    assert len(plans1) == 2
    for p in plans1:
        assert p["company_id"] == company_1

    # Filter by company_2
    res2 = client.get(f"/api/v1/plans?company_id={company_2}")
    assert res2.status_code == 200
    plans2 = res2.json()
    assert len(plans2) == 1
    assert plans2[0]["name"] == "Plan 2-A"


def test_update_and_delete_plan(client: TestClient):
    """
    Test patching and deleting an expansion plan.
    """
    company_id = create_sample_company(client)
    create_res = client.post(
        "/api/v1/plans",
        json={"company_id": company_id, "name": "Initial Name", "target_country_code": "SG"},
    )
    plan_id = create_res.json()["id"]

    # PATCH
    patch_res = client.patch(
        f"/api/v1/plans/{plan_id}",
        json={"name": "Updated Strategy 2026", "target_country_code": "AE"},
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["name"] == "Updated Strategy 2026"
    assert updated["target_country_code"] == "AE"

    # DELETE
    del_res = client.delete(f"/api/v1/plans/{plan_id}")
    assert del_res.status_code == 204

    # Verify 404 after deletion
    verify_res = client.get(f"/api/v1/plans/{plan_id}")
    assert verify_res.status_code == 404
