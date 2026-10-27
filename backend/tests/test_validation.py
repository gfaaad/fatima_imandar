"""
Tests for input validation, schema constraints, and safe error handling.
"""

from fastapi.testclient import TestClient


def test_invalid_uuid_format_returns_422(client: TestClient):
    """
    Providing a non-UUID string in path parameter returns 422 Unprocessable Entity.
    """
    res1 = client.get("/api/v1/companies/invalid-uuid-string")
    assert res1.status_code == 422
    assert "detail" in res1.json()

    res2 = client.get("/api/v1/plans/12345")
    assert res2.status_code == 422

    res3 = client.patch("/api/v1/workforce/not-uuid", json={"headcount": 2})
    assert res3.status_code == 422


def test_missing_required_fields_company(client: TestClient):
    """
    Creating a company without required fields returns 422.
    """
    res = client.post("/api/v1/companies", json={"name": "Only Name"})
    assert res.status_code == 422
    errors = res.json()["detail"]
    assert len(errors) >= 1


def test_invalid_workforce_constraints(client: TestClient):
    """
    Workforce count less than 1 or negative salary must fail validation with 422.
    """
    # 1. Create valid company and plan
    c_res = client.post(
        "/api/v1/companies",
        json={
            "name": "Val Co",
            "current_country": "India",
            "industry": "Software",
        },
    )
    company_id = c_res.json()["id"]

    p_res = client.post(
        "/api/v1/plans",
        json={
            "company_id": company_id,
            "title": "Val Plan",
            "target_country_code": "SG",
        },
    )
    plan_id = p_res.json()["id"]

    # Count = 0 (violates ge=1)
    bad_count_res = client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={"role": "Engineer", "headcount": 0, "experience": "Entry"},
    )
    assert bad_count_res.status_code == 422

    # Negative salary (violates ge=0)
    bad_salary_res = client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={
            "role": "Engineer",
            "headcount": 1,
            "experience": "Entry",
            "expected_monthly_salary": -500.0,
        },
    )
    assert bad_salary_res.status_code == 422
