"""
End-to-end integration test matching the exact frontend client workflows.
Simulates:
1. Company registration
2. Expansion plan creation
3. Adding multiple workforce role requirements
4. Querying plan with attached workforce
5. Patching cost overrides and completed checklist steps
6. Deleting plan and verifying cascade cleanup
"""

from fastapi.testclient import TestClient


def test_frontend_full_lifecycle_flow(client: TestClient):
    # Step 1: Create company from onboarding/landing form
    company_payload = {
        "name": "ApexMetrics Global Ltd",
        "current_country": "India",
        "industry": "Software / SaaS",
        "company_size": "11-50 employees",
        "expansion_objective": "Open sales office",
    }
    c_res = client.post("/api/v1/companies", json=company_payload)
    assert c_res.status_code == 201, c_res.text
    company = c_res.json()
    assert company["name"] == "ApexMetrics Global Ltd"
    company_id = company["id"]

    # Step 2: Create expansion plan
    plan_payload = {
        "company_id": company_id,
        "name": "Singapore Expansion Strategy 2026",
        "target_country_code": "SG",
        "budget": 6000000,
        "currency": "INR",
        "timeline": "3-6 months",
        "factorWeights": {
            "market": 20,
            "cost": 25,
            "labour": 25,
            "businessEnvironment": 10,
            "regulatory": 15,
            "risk": 5,
        },
        "profile": {
            "name": "ApexMetrics Global Ltd",
            "currentCountry": "India",
            "industry": "Software / SaaS",
            "annualRevenueUSD": 450000,
            "currentEmployees": 18,
            "expansionBudgetHomeCurrency": 6000000,
            "homeCurrency": "INR",
        },
        "completedChecklistIds": ["chk-1"],
    }
    p_res = client.post("/api/v1/plans", json=plan_payload)
    assert p_res.status_code == 201, p_res.text
    plan = p_res.json()
    assert plan["name"] == "Singapore Expansion Strategy 2026"
    assert plan["company_id"] == company_id
    plan_id = plan["id"]

    # Step 3: Add workforce roles
    wf1_res = client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={
            "role": "Customer Support",
            "count": 10,
            "experience": "Entry",
            "preference": "Local employee",
            "salary_expectation_monthly_usd": 2800.0,
        },
    )
    assert wf1_res.status_code == 201
    wf1_id = wf1_res.json()["id"]

    wf2_res = client.post(
        f"/api/v1/plans/{plan_id}/workforce",
        json={
            "role": "Software / IT",
            "count": 5,
            "experience": "Senior",
            "preference": "Foreign employee",
            "salary_expectation_monthly_usd": 6500.0,
        },
    )
    assert wf2_res.status_code == 201
    wf2_id = wf2_res.json()["id"]

    # Step 4: Query full plan detail (matching frontend loadPlan)
    detail_res = client.get(f"/api/v1/plans/{plan_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["id"] == plan_id
    assert len(detail["workforce"]) == 2
    role_names = [w["role"] for w in detail["workforce"]]
    assert "Customer Support" in role_names
    assert "Software / IT" in role_names

    # Step 5: Update cost overrides and checklist
    patch_res = client.patch(
        f"/api/v1/plans/{plan_id}",
        json={
            "costOverrides": {"office_rent": 5200.0},
            "completedChecklistIds": ["chk-1", "chk-2"],
        },
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["cost_overrides"]["office_rent"] == 5200.0
    assert "chk-2" in patched["completed_checklist"]

    # Step 6: Delete plan and verify cascade
    del_res = client.delete(f"/api/v1/plans/{plan_id}")
    assert del_res.status_code == 204

    # Verify plan no longer exists
    assert client.get(f"/api/v1/plans/{plan_id}").status_code == 404

    # Verify workforce was cascaded
    assert client.delete(f"/api/v1/workforce/{wf1_id}").status_code == 404
    assert client.delete(f"/api/v1/workforce/{wf2_id}").status_code == 404
