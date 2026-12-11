"""Authentication and workspace authorisation (auth ENABLED, HS256 test secret)."""

import time
import uuid

import jwt
import pytest

from app.core.config import settings
from app.models.platform import WorkspaceMember

SUPABASE_URL = "https://unit-test.supabase.co"
SECRET = "test-secret-at-least-32-bytes-long-0123456789"


@pytest.fixture(autouse=True)
def auth_on(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", SUPABASE_URL)
    monkeypatch.setattr(settings, "SUPABASE_JWT_SECRET", SECRET)
    yield


def token(sub, *, exp_in=3600, aud="authenticated", iss=f"{SUPABASE_URL}/auth/v1", email=None, secret=SECRET):
    claims = {"sub": str(sub), "aud": aud, "iss": iss, "exp": int(time.time()) + exp_in,
              "role": "authenticated", "email": email or f"{str(sub)[:8]}@example.test"}
    return jwt.encode(claims, secret, algorithm="HS256")


def h(sub, **kw):
    return {"Authorization": f"Bearer {token(sub, **kw)}"}


def snapshot_body(name="Acme"):
    return {
        "company": {"name": name, "headquarters_country": "India", "industry": "FinTech"},
        "title": f"{name} plan", "target_country_code": "SG", "currency": "INR",
        "workforce": [{"role_category": "Sales", "headcount": 2, "currency": "USD"}],
    }


ALICE, BOB, CAROL = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def test_missing_and_bad_tokens_rejected(client):
    assert client.get("/api/v1/plans").status_code == 401
    assert client.get("/api/v1/plans", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
    assert client.get("/api/v1/plans", headers=h(ALICE, exp_in=-120)).status_code == 401
    assert client.get("/api/v1/plans", headers=h(ALICE, aud="anon")).status_code == 401
    assert client.get("/api/v1/plans", headers=h(ALICE, iss="https://evil.example/auth/v1")).status_code == 401
    assert client.get("/api/v1/plans", headers=h(ALICE, secret="wrong-secret-wrong-secret-wrong-secret!")).status_code == 401
    r = client.get("/api/v1/plans")
    assert r.json()["code"] == "unauthorized"


def test_first_sign_in_provisions_owner_workspace(client):
    me = client.get("/api/v1/me", headers=h(ALICE)).json()
    assert me["auth_mode"] == "supabase"
    assert len(me["workspaces"]) == 1 and me["workspaces"][0]["role"] == "owner"
    # Idempotent: a second request does not create another workspace
    assert len(client.get("/api/v1/me", headers=h(ALICE)).json()["workspaces"]) == 1


def test_cross_workspace_isolation(client):
    pid = str(uuid.uuid4())
    r = client.put(f"/api/v1/plans/{pid}/snapshot", json=snapshot_body("Alice Co"), headers=h(ALICE))
    assert r.status_code == 201, r.text
    company_id = r.json()["plan"]["company_id"]

    # Bob cannot see, read, modify, overwrite or delete Alice's data — and gets 404, not 403.
    assert all(p["id"] != pid for p in client.get("/api/v1/plans", headers=h(BOB)).json())
    assert client.get(f"/api/v1/plans/{pid}", headers=h(BOB)).status_code == 404
    assert client.patch(f"/api/v1/plans/{pid}", json={"title": "pwned"}, headers=h(BOB)).status_code == 404
    assert client.put(f"/api/v1/plans/{pid}/snapshot", json=snapshot_body("Bob Co"), headers=h(BOB)).status_code == 404
    assert client.delete(f"/api/v1/plans/{pid}", headers=h(BOB)).status_code == 404
    assert client.get(f"/api/v1/companies/{company_id}", headers=h(BOB)).status_code == 404
    assert client.get(f"/api/v1/plans/{pid}/workforce", headers=h(BOB)).status_code == 404

    # Bob also cannot attach a new plan to Alice's company by id
    body = snapshot_body("Bob Co")
    body["company"]["id"] = company_id
    assert client.put(f"/api/v1/plans/{uuid.uuid4()}/snapshot", json=body, headers=h(BOB)).status_code == 404

    # Alice's data is intact
    plan = client.get(f"/api/v1/plans/{pid}", headers=h(ALICE)).json()
    assert plan["title"] == "Alice Co plan"
    assert plan["company"]["name"] == "Alice Co"


def test_viewer_can_read_but_not_write(client, db_session):
    pid = str(uuid.uuid4())
    client.put(f"/api/v1/plans/{pid}/snapshot", json=snapshot_body(), headers=h(ALICE))
    ws_id = uuid.UUID(client.get("/api/v1/me", headers=h(ALICE)).json()["active_workspace_id"])
    client.get("/api/v1/me", headers=h(CAROL))  # Carol signs in (gets her own workspace)
    db_session.add(WorkspaceMember(workspace_id=ws_id, user_id=CAROL, role="viewer"))
    db_session.commit()

    carol = {**h(CAROL), "X-Workspace-ID": str(ws_id)}
    assert client.get(f"/api/v1/plans/{pid}", headers=carol).status_code == 200
    r = client.patch(f"/api/v1/plans/{pid}", json={"title": "x"}, headers=carol)
    assert r.status_code == 403 and r.json()["code"] == "forbidden"
    assert client.put(f"/api/v1/plans/{pid}/snapshot", json=snapshot_body(), headers=carol).status_code == 403
    assert client.delete(f"/api/v1/plans/{pid}", headers=carol).status_code == 403


def test_analyst_cannot_delete(client, db_session):
    pid = str(uuid.uuid4())
    client.put(f"/api/v1/plans/{pid}/snapshot", json=snapshot_body(), headers=h(ALICE))
    ws_id = uuid.UUID(client.get("/api/v1/me", headers=h(ALICE)).json()["active_workspace_id"])
    client.get("/api/v1/me", headers=h(BOB))
    db_session.add(WorkspaceMember(workspace_id=ws_id, user_id=BOB, role="analyst"))
    db_session.commit()
    bob = {**h(BOB), "X-Workspace-ID": str(ws_id)}
    assert client.patch(f"/api/v1/plans/{pid}", json={"title": "Edited by analyst"}, headers=bob).status_code == 200
    assert client.delete(f"/api/v1/plans/{pid}", headers=bob).status_code == 403
    assert client.delete(f"/api/v1/plans/{pid}", headers=h(ALICE)).status_code == 204


def test_user_id_in_body_is_ignored(client, db_session):
    from app.models.expansion_plan import ExpansionPlan

    pid = uuid.uuid4()
    body = {**snapshot_body(), "created_by": str(BOB), "user_id": str(BOB), "owner_id": str(BOB)}
    body["company"]["created_by"] = str(BOB)
    assert client.put(f"/api/v1/plans/{pid}/snapshot", json=body, headers=h(ALICE)).status_code == 201
    plan = db_session.get(ExpansionPlan, pid)
    assert plan.created_by == ALICE
    assert plan.company.created_by == ALICE


def test_workspace_header_must_be_a_membership(client):
    client.get("/api/v1/me", headers=h(BOB))
    r = client.get("/api/v1/plans", headers={**h(ALICE), "X-Workspace-ID": str(uuid.uuid4())})
    assert r.status_code == 403


def test_plan_changes_are_audited(client):
    pid = str(uuid.uuid4())
    client.put(f"/api/v1/plans/{pid}/snapshot", json=snapshot_body(), headers=h(ALICE))
    body = snapshot_body()
    body["title"] = "Renamed"
    client.put(f"/api/v1/plans/{pid}/snapshot", json=body, headers=h(ALICE))
    events = client.get(f"/api/v1/audit?entity_type=expansion_plan&entity_id={pid}", headers=h(ALICE)).json()
    actions = [e["action"] for e in events]
    assert actions == ["plan.updated", "plan.created"]
    assert events[0]["changes"]["title"] == {"from": "Acme plan", "to": "Renamed"}
    assert events[0]["actor_id"] == str(ALICE)


def test_notifications_are_private(client, db_session):
    from app.models.platform import Notification

    client.get("/api/v1/me", headers=h(ALICE))
    n = Notification(user_id=ALICE, category="system", title="Hi", message="For Alice")
    db_session.add(n)
    db_session.commit()
    assert len(client.get("/api/v1/notifications", headers=h(ALICE)).json()) == 1
    assert client.get("/api/v1/notifications", headers=h(BOB)).json() == []
    assert client.post(f"/api/v1/notifications/{n.id}/read", headers=h(BOB)).status_code == 404
    assert client.post(f"/api/v1/notifications/{n.id}/read", headers=h(ALICE)).status_code == 204


def test_first_account_receives_legacy_single_user_data(client, db_session):
    """Data created before sign-in existed (workspace_id NULL) goes to the project's first
    account automatically; a later account gets none of it."""
    from app.models.company import Company
    from app.models.expansion_plan import ExpansionPlan
    from app.models.platform import Workspace

    assert db_session.query(Workspace).count() == 0
    legacy = Company(name="Legacy Co", headquarters_country="India", industry="FinTech")
    db_session.add(legacy)
    db_session.flush()
    db_session.add(ExpansionPlan(company_id=legacy.id, title="Legacy plan", target_country_code="SG"))
    db_session.commit()

    first, second = uuid.uuid4(), uuid.uuid4()
    plans = client.get("/api/v1/plans", headers=h(first)).json()
    assert [p["title"] for p in plans] == ["Legacy plan"]
    assert client.get("/api/v1/plans", headers=h(second)).json() == []
    db_session.expire_all()
    assert db_session.query(Company).filter(Company.workspace_id.is_(None)).count() == 0
