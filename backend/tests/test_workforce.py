"""
Tests for WorkforceRequirement CRUD API routes.
"""

import uuid
from fastapi.testclient import TestClient


def create_sample_plan(client: TestClient) -> str:
    # 1. Create company
    c_res = client.post(
        "/api/v1/companies",
        json={
            "name": "Workforce Test Co",
            "current_country": "India",
            "industry": "Software / SaaS",
            "business_model": "B2B",
        },
    )
    company_id = c_res.json()["id"]

    # 2. Create plan
    p_res = client.post(
        "/api/v1/plans",
        json={
            "company_id": company_id,
            "name": "Hiring Plan 2026",
            "target_country_code": "SG",
        },
    )
    return p_res.json()["id"]


def test_create_and_list_plan_workforce(client: TestClient):
    """
    Test adding and listing workforce requirements under a plan.
    """
    plan_id = create_sample_plan(client)

    wf_payload = {
        "role": "Software / IT",
        "count": 5,
        "experience": "Senior",
        "skill_level": "Skilled",
        "salary_expectation_monthly_usd": 6500.0,
        "languages": ["English"],
        "language_requirement": "English fluency",
        "work_mode": "Hybrid",
        "preference": "Foreign employee",
        "qualification": "B.S. in Computer Science",
    }

    create_res = client.post(f"/api/v1/plans/{plan_id}/workforce", json=wf_payload)
    assert create_res.status_code == 201, create_res.text
    wf_data = create_res.json()
    assert wf_data["role"] == "Software / IT"
    assert wf_data["count"] == 5
    assert wf_data["plan_id"] == plan_id
    workforce_id = wf_data["id"]

    # Add second role
    client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={
            "role": "Customer Support",
            "count": 10,
            "experience": "Entry",
            "salary_expectation_monthly_usd": 2800.0,
        },
    )

    # List workforce for plan
    list_res = client.get(f"/api/v1/plans/{plan_id}/workforce")
    assert list_res.status_code == 200
    roles = list_res.json()
    assert len(roles) == 2
    role_names = [r["role"] for r in roles]
    assert "Software / IT" in role_names
    assert "Customer Support" in role_names


def test_create_workforce_nonexistent_plan(client: TestClient):
    """
    Adding workforce to nonexistent plan must return 404.
    """
    fake_plan_id = str(uuid.uuid4())
    res = client.post(
        f"/api/v1/plans/{fake_plan_id}/workforce",
        json={"role": "Sales", "count": 2, "experience": "Mid"},
    )
    assert res.status_code == 404
    assert "does not exist" in res.json()["detail"].lower()


def test_update_and_delete_workforce(client: TestClient):
    """
    Test direct PATCH and DELETE on /api/v1/workforce/{workforce_id}.
    """
    plan_id = create_sample_plan(client)
    create_res = client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={"role": "Marketing", "count": 2, "experience": "Mid", "salary_expectation_monthly_usd": 4000.0},
    )
    workforce_id = create_res.json()["id"]

    # PATCH
    patch_res = client.patch(
        f"/api/v1/workforce/{workforce_id}",
        json={"count": 4, "salary_expectation_monthly_usd": 4500.0, "work_mode": "Remote"},
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["count"] == 4
    assert updated["salary_expectation_monthly_usd"] == 4500.0
    assert updated["work_mode"] == "Remote"

    # DELETE
    del_res = client.delete(f"/api/v1/workforce/{workforce_id}")
    assert del_res.status_code == 204

    # Verify not found on subsequent patch
    verify_patch = client.patch(f"/api/v1/workforce/{workforce_id}", json={"count": 5})
    assert verify_patch.status_code == 404


def test_cascade_delete_workforce_when_plan_deleted(client: TestClient):
    """
    Deleting an expansion plan must automatically cascade and remove its workforce requirements.
    """
    plan_id = create_sample_plan(client)
    create_res = client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={"role": "Finance", "count": 1, "experience": "Senior"},
    )
    workforce_id = create_res.json()["id"]

    # Delete the parent plan
    del_plan_res = client.delete(f"/api/v1/plans/{plan_id}")
    assert del_plan_res.status_code == 204

    # The child workforce requirement should now be gone (404)
    del_wf_res = client.delete(f"/api/v1/workforce/{workforce_id}")
    assert del_wf_res.status_code == 404
