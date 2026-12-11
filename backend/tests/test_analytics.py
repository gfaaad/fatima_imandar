"""Risk engine, Monte Carlo, reports and document extraction — no network calls."""

import uuid
from unittest.mock import AsyncMock, patch

import pytest

from app.schemas.economic import CountryEconomicProfile, EconomicIndicatorItem
from app.services import document_service, monte_carlo, risk_engine
from tests.test_plan_snapshot import _snapshot

LINES = [{"name": "Office", "low": 80_000, "most_likely": 100_000, "high": 140_000},
         {"name": "Salaries", "low": 400_000, "most_likely": 450_000, "high": 550_000}]


def _plan(client):
    pid = str(uuid.uuid4())
    assert client.put(f"/api/v1/plans/{pid}/snapshot", json=_snapshot()).status_code == 201
    return pid


# ---------- Monte Carlo ----------
def test_monte_carlo_is_reproducible_with_seed():
    a = monte_carlo.run_simulation(LINES, 4000, seed=7, fx_volatility_pct=5)
    b = monte_carlo.run_simulation(LINES, 4000, seed=7, fx_volatility_pct=5)
    c = monte_carlo.run_simulation(LINES, 4000, seed=8, fx_volatility_pct=5)
    assert a == b
    assert a["p50"] != c["p50"]


def test_monte_carlo_percentiles_ordered_and_bounded():
    r = monte_carlo.run_simulation(LINES, 5000, seed=1, fx_volatility_pct=0, budget=600_000)
    assert r["p10"] <= r["p50"] <= r["p90"]
    assert 480_000 <= r["min"] and r["max"] <= 690_000  # no FX shock → within sum of bounds
    assert 0.0 <= r["probability_within_budget"] <= 1.0
    assert sum(b["count"] for b in r["histogram"]) == 5000


def test_monte_carlo_degenerate_line():
    r = monte_carlo.run_simulation([{"name": "Fixed", "low": 10, "most_likely": 10, "high": 10}], 200, seed=1)
    assert r["p10"] == r["p50"] == r["p90"] == 10


def test_simulation_endpoint_validates_and_runs(client):
    pid = _plan(client)
    bad = client.post(f"/api/v1/plans/{pid}/simulations",
                      json={"country_code": "SG", "lines": [{"name": "x", "low": 5, "most_likely": 1, "high": 9}]})
    assert bad.status_code == 422
    body = {"country_code": "SG", "lines": LINES, "iterations": 1000, "seed": 3, "fx_volatility_pct": 4}
    r1 = client.post(f"/api/v1/plans/{pid}/simulations", json=body).json()
    r2 = client.post(f"/api/v1/plans/{pid}/simulations", json=body).json()
    assert r1["seed"] == 3 and r1["results"] == r2["results"]
    assert r1["assumptions"]["fx_volatility_source"] == "user-specified"


def test_simulation_unknown_plan_404(client):
    r = client.post(f"/api/v1/plans/{uuid.uuid4()}/simulations",
                    json={"country_code": "SG", "lines": LINES, "fx_volatility_pct": 0})
    assert r.status_code == 404


# ---------- Risk engine ----------
def _item(key, value):
    return EconomicIndicatorItem(indicator_id=key, indicator_name=key, value=value, formatted_value=str(value),
                                 year="2024", retrieved_at="2026-01-01T00:00:00Z", data_status="actual")


@pytest.mark.anyio
async def test_risk_engine_marks_missing_data_unavailable_not_invented():
    empty = CountryEconomicProfile(country_code="SG", country_name="Singapore", retrieved_at="2026-01-01T00:00:00Z")
    with patch("app.services.risk_engine.EconomicService.get_country_indicators", AsyncMock(return_value=empty)), \
         patch("app.services.risk_engine.fx_volatility", AsyncMock(return_value={"available": False, "note": "x"})):
        r = await risk_engine.assess_country_risk("SG", {"currency": "INR", "workforce": [], "timeline": "3-6 months"})
    assert len(r["categories"]) == 8
    unavailable = [c for c in r["categories"] if c["basis"] == "unavailable"]
    assert unavailable and all(c["score"] is None for c in unavailable)
    assert r["measured_categories"] == 0


@pytest.mark.anyio
async def test_risk_engine_inverts_wgi():
    keys = {k for k, _ in risk_engine.WGI_KEYS.values()}
    prof = CountryEconomicProfile(country_code="SG", country_name="Singapore", retrieved_at="2026-01-01T00:00:00Z",
                                  indicators={k: _item(k, 90.0) for k in keys})
    with patch("app.services.risk_engine.EconomicService.get_country_indicators", AsyncMock(return_value=prof)), \
         patch("app.services.risk_engine.fx_volatility", AsyncMock(return_value={"available": False, "note": "x"})):
        r = await risk_engine.assess_country_risk("SG", {"currency": "INR", "workforce": [], "timeline": "3-6 months"})
    gov = [c for c in r["categories"] if c["id"] in risk_engine.WGI_KEYS]
    assert all(c["score"] == 10.0 and c["basis"] == "measured" for c in gov)


# ---------- Reports ----------
def test_csv_and_pdf_reports(client):
    pid = _plan(client)
    csv = client.get(f"/api/v1/plans/{pid}/report?format=csv")
    assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]
    assert "Acme Labs" in csv.text
    pdf = client.get(f"/api/v1/plans/{pid}/report?format=pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.get(f"/api/v1/plans/{pid}/report?format=xls").status_code == 422


# ---------- Documents ----------
def test_document_type_detection_checks_content():
    assert document_service.detect_type("a.pdf", b"%PDF-1.7 ...") == "application/pdf"
    assert document_service.detect_type("a.pdf", b"MZ\x90 not a pdf") is None
    assert document_service.detect_type("a.exe", b"%PDF") is None
    assert document_service.detect_type("a.txt", b"\xff\xfe\xfa bad") is None


def test_document_extraction_only_keeps_supported_quotes():
    text = "Acme Robotics has 120 employees and annual revenue of USD 14.5 million."
    fake_ai = '{"employee_count": {"value": 120, "quote": "120 employees"}, "industry": {"value": "Banking", "quote": "a leading bank"}}'
    with patch("app.services.document_service.rag_service._generate_with_gemini", return_value=(fake_ai, "test-model", None)):
        out = document_service.propose_fields(text)
    assert out["fields"]["employee_count"]["value"] == 120
    assert "industry" not in out["fields"] and "industry" in out["unsupported_discarded"]
    assert out["fields"]["annual_revenue_usd"]["value"] == 14_500_000


def test_document_upload_rejects_bad_type(client):
    r = client.post("/api/v1/documents", files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert r.status_code == 415


def test_document_upload_preview_without_workspace(client):
    with patch("app.services.document_service.rag_service._generate_with_gemini", return_value=(None, None, "off")):
        r = client.post("/api/v1/documents", files={"file": ("p.txt", b"We employ 45 staff in Pune.", "text/plain")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["persisted"] is False
    assert body["extraction"]["fields"]["employee_count"]["value"] == 45
