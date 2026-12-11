"""PUT /api/v1/plans/{id}/snapshot — idempotent, transactional full-plan upsert."""

import uuid
from unittest.mock import patch


def _snapshot(**overrides):
    body = {
        "company": {"name": "Acme Labs", "headquarters_country": "India", "industry": "FinTech",
                    "business_scale": "11-50 employees", "expansion_objective": "Enter a new market"},
        "title": "Acme → Singapore",
        "target_country_code": "SG",
        "budget": 5000000,
        "currency": "INR",
        "timeline": "3-6 months",
        "factor_weights": {"market": 20, "cost": 25, "labour": 25, "regulatory": 15, "risk": 5, "businessEnvironment": 10},
        "profile_data": {"objectives": ["Enter a new market"], "selectedCountries": ["SG", "AE"]},
        "workforce": [
            {"role_category": "Software / IT", "headcount": 3, "expected_monthly_salary": 6000, "currency": "USD"},
            {"role_category": "Sales", "headcount": 1, "expected_monthly_salary": 5000, "currency": "USD"},
        ],
    }
    body.update(overrides)
    return body


def test_snapshot_create_then_retry_is_idempotent(client):
    plan_id = str(uuid.uuid4())
    r1 = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot())
    assert r1.status_code == 201, r1.text
    assert r1.json()["created"] is True
    assert len(r1.json()["plan"]["workforce"]) == 2

    r2 = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot())
    assert r2.status_code == 200
    assert r2.json()["created"] is False

    plans = client.get("/api/v1/plans").json()
    assert [p["id"] for p in plans].count(plan_id) == 1
    companies = client.get("/api/v1/companies").json()
    assert sum(1 for c in companies if c["name"] == "Acme Labs") == 1


def test_snapshot_replaces_workforce_and_updates_company(client):
    plan_id = str(uuid.uuid4())
    first = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot()).json()["plan"]
    keep = next(w for w in first["workforce"] if w["role_category"] == "Sales")

    body = _snapshot(
        company={"name": "Acme Labs Pte", "headquarters_country": "India", "industry": "FinTech"},
        workforce=[{"id": keep["id"], "role_category": "Sales", "headcount": 4, "currency": "USD"}],
    )
    updated = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=body).json()["plan"]
    assert len(updated["workforce"]) == 1
    assert updated["workforce"][0]["id"] == keep["id"]
    assert updated["workforce"][0]["headcount"] == 4
    assert updated["company"]["name"] == "Acme Labs Pte"
    assert updated["profile_data"]["selectedCountries"] == ["SG", "AE"]


def test_snapshot_omitting_workforce_leaves_it_untouched(client):
    plan_id = str(uuid.uuid4())
    client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot())
    body = _snapshot(title="Renamed")
    body.pop("workforce")
    plan = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=body).json()["plan"]
    assert plan["title"] == "Renamed"
    assert len(plan["workforce"]) == 2


def test_snapshot_failure_rolls_back_everything(client):
    from fastapi.testclient import TestClient
    from app.main import app

    plan_id = str(uuid.uuid4())
    before = len(client.get("/api/v1/companies").json())
    raw = TestClient(app, raise_server_exceptions=False)
    with patch("app.services.plan_service.WorkforceRequirement", side_effect=RuntimeError("boom")):
        r = raw.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot())
    assert r.status_code == 500
    assert "boom" not in r.text  # internal errors are not leaked
    assert client.get(f"/api/v1/plans/{plan_id}").status_code == 404
    assert len(client.get("/api/v1/companies").json()) == before


def test_snapshot_validation(client):
    plan_id = str(uuid.uuid4())
    assert client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot(target_country_code="Singapore")).status_code == 422
    bad = _snapshot(workforce=[{"role_category": "Sales", "headcount": 0}])
    assert client.put(f"/api/v1/plans/{plan_id}/snapshot", json=bad).status_code == 422


def test_snapshot_persists_workflow_position(client):
    plan_id = str(uuid.uuid4())
    body = _snapshot(current_step=4, workflow_state={"completed": ["profile", "documents", "countries"]})
    assert client.put(f"/api/v1/plans/{plan_id}/snapshot", json=body).status_code == 201
    plan = client.get(f"/api/v1/plans/{plan_id}").json()
    assert plan["current_step"] == 4
    assert plan["workflow_state"]["completed"] == ["profile", "documents", "countries"]
    assert client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot(current_step=12)).status_code == 422
