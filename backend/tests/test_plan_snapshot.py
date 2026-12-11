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


def test_plan_progress_counts_saved_work(client, db_session):
    """Workflow completion is derived from saved artifacts, never from clicks."""
    from app.models.expansion_plan import ExpansionPlan
    from app.models.platform import RiskAssessment, SimulationRun, Workspace

    plan_id = str(uuid.uuid4())
    assert client.put(f"/api/v1/plans/{plan_id}/snapshot", json=_snapshot()).status_code == 201

    body = client.get(f"/api/v1/plans/{plan_id}/progress").json()
    assert body["workforce_roles"] == 2
    assert body["simulation_runs"] == 0 and body["risk_assessments"] == 0 and body["reports"] == 0
    assert body["documents_uploaded"] == 0 and body["last_activity_at"] is None

    # Simulations and risk assessments are persisted only for workspace plans.
    ws = Workspace(name="Progress test")
    db_session.add(ws)
    db_session.flush()
    plan = db_session.get(ExpansionPlan, uuid.UUID(plan_id))
    plan.workspace_id = ws.id
    db_session.add_all([
        SimulationRun(workspace_id=ws.id, plan_id=plan.id, country_code="SG", seed=1, iterations=1000,
                      assumptions={}, results={}),
        RiskAssessment(workspace_id=ws.id, plan_id=plan.id, country_code="SG", method_version="t", results={}),
    ])
    db_session.commit()

    after = client.get(f"/api/v1/plans/{plan_id}/progress").json()
    assert after["simulation_runs"] == 1
    assert after["risk_assessments"] == 1
    assert after["reports"] == 0
    assert after["last_activity_at"] is not None


def test_plan_progress_unknown_plan_is_404(client):
    assert client.get(f"/api/v1/plans/{uuid.uuid4()}/progress").status_code == 404


def test_snapshot_stores_expansion_form_inputs(client):
    """The expansion form saves company details, its position and optional budget fields."""
    plan_id = str(uuid.uuid4())
    body = _snapshot(
        company={
            "name": "Acme Labs", "headquarters_country": "India", "industry": "FinTech",
            "business_model": "B2B", "annual_revenue_usd": 450000, "employee_count": 24,
            "website": "https://acme.example",
        },
        profile_data={
            "selectedCountries": ["SG", "AE"],
            "monthlyOperatingBudgetHomeCurrency": 900000,
            "financialConstraints": "Second tranche after month 6",
        },
        workflow_state={"onboarding": {"step": 3}},
    )
    saved = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=body).json()["plan"]
    assert saved["workflow_state"]["onboarding"] == {"step": 3}
    assert saved["profile_data"]["monthlyOperatingBudgetHomeCurrency"] == 900000
    assert saved["profile_data"]["financialConstraints"] == "Second tranche after month 6"
    company = client.get(f"/api/v1/companies/{saved['company_id']}").json()
    assert company["website"] == "https://acme.example"
    assert company["business_model"] == "B2B"
    assert company["employee_count"] == 24
    assert float(company["annual_revenue_usd"]) == 450000

    # Submitting the form records completion; resuming later keeps it.
    done = _snapshot(workflow_state={"onboarding": {"step": 5, "completedAt": "2026-12-11T10:00:00Z"}})
    reloaded = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=done).json()["plan"]
    assert reloaded["workflow_state"]["onboarding"]["completedAt"] == "2026-12-11T10:00:00Z"


def test_snapshot_rejects_a_website_without_scheme(client):
    body = _snapshot(company={"name": "Acme", "headquarters_country": "India", "industry": "FinTech",
                              "website": "acme.example"})
    r = client.put(f"/api/v1/plans/{uuid.uuid4()}/snapshot", json=body)
    assert r.status_code == 422


def test_snapshot_keeps_role_details(client):
    plan_id = str(uuid.uuid4())
    body = _snapshot(workforce=[{"role_category": "Sales", "headcount": 2, "currency": "USD",
                                 "details": {"languageRequirement": "Arabic", "qualification": "MBA"}}])
    saved = client.put(f"/api/v1/plans/{plan_id}/snapshot", json=body).json()["plan"]
    assert saved["workforce"][0]["details"] == {"languageRequirement": "Arabic", "qualification": "MBA"}


def test_snapshot_accepts_step_one_without_a_target_country(client):
    """Regression: the form's first save has no country yet and was rejected, so no new plan could be started."""
    pid = str(uuid.uuid4())
    body = {"company": {"name": "Draft Co", "headquarters_country": "India", "industry": "FinTech"},
            "title": "Draft", "target_country_code": None, "currency": "USD", "current_step": 2}
    r = client.put(f"/api/v1/plans/{pid}/snapshot", json=body)
    assert r.status_code in (200, 201), r.text
    assert client.get(f"/api/v1/plans/{pid}").json()["target_country_code"] is None
    assert client.put(f"/api/v1/plans/{pid}/snapshot", json={**body, "target_country_code": ""}).status_code == 422
