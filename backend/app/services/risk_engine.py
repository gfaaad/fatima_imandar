"""Country risk engine — 8 categories, each labelled *measured* or *rule-based*.

Measured categories are computed from published data (World Bank WGI/WDI, ECB FX
history) and carry source, period and value. Rule-based categories come from plan
inputs and documented rules; they are never presented as measurements.

Score scale: 0 (lowest risk) … 100 (highest risk).
"""

from __future__ import annotations

import logging
import statistics
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings
from app.services.economic_service import EconomicService

logger = logging.getLogger("argus.services.risk")

METHOD_VERSION = "risk-2026.12-1"

# Currencies with a formal USD peg (central-bank policy, not a statistical estimate).
USD_PEGS = {"AE": ("AED", "Central Bank of the UAE peg, 3.6725 AED/USD")}
CURRENCY = {"SG": "SGD", "AE": "AED", "DE": "EUR", "IN": "INR", "GB": "GBP", "US": "USD", "JP": "JPY", "AU": "AUD", "CA": "CAD"}

WGI_KEYS = {
    "political": ("wgi_political_stability", "Political stability"),
    "regulatory": ("wgi_regulatory_quality", "Regulatory quality"),
    "legal": ("wgi_rule_of_law", "Rule of law"),
    "corruption": ("wgi_control_of_corruption", "Control of corruption"),
}


def _band(score: float) -> str:
    return "low" if score < 25 else "moderate" if score < 50 else "elevated" if score < 75 else "high"


def _clamp(x: float) -> float:
    return round(max(0.0, min(100.0, x)), 1)


async def fx_volatility(country_code: str, home_currency: str, days: int = 365) -> Dict[str, Any]:
    """Annualised volatility of daily log returns of the destination currency vs the home currency (ECB)."""
    import math

    target = CURRENCY.get(country_code)
    home = home_currency.upper()
    if country_code in USD_PEGS and home == "USD":
        return {"available": True, "annualised_vol_pct": 0.0, "note": USD_PEGS[country_code][1]}
    if not target or target == home:
        return {"available": True, "annualised_vol_pct": 0.0, "note": "Same currency"}
    # AED is not published by the ECB; use USD as its proxy (exact under the peg).
    quote = "USD" if target == "AED" else target
    base = "USD" if home == "AED" else home
    if quote == base:
        return {"available": True, "annualised_vol_pct": 0.0, "note": "Pegged to the same anchor (USD)"}
    start = (date.today() - timedelta(days=days)).isoformat()
    url = f"{settings.FRANKFURTER_API_URL}/{start}.."
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            r = await client.get(url, params={"base": base, "symbols": quote})
            r.raise_for_status()
            rates = r.json().get("rates", {})
    except Exception as exc:
        logger.warning("FX history unavailable: %s", type(exc).__name__)
        return {"available": False, "note": "ECB rate history unavailable"}
    series = [v[quote] for _, v in sorted(rates.items()) if quote in v]
    if len(series) < 30:
        return {"available": False, "note": "Insufficient ECB history"}
    rets = [math.log(b / a) for a, b in zip(series, series[1:]) if a > 0 and b > 0]
    vol = statistics.pstdev(rets) * math.sqrt(252) * 100
    return {"available": True, "annualised_vol_pct": round(vol, 2), "observations": len(series),
            "period": f"{start} to {date.today().isoformat()}",
            "note": f"{base}/{quote} daily ECB reference rates" + (" (AED via USD peg)" if target == "AED" or home == "AED" else "")}


async def assess_country_risk(country_code: str, plan_inputs: Dict[str, Any]) -> Dict[str, Any]:
    code = country_code.upper()
    keys = [k for k, _ in WGI_KEYS.values()] + ["inflation", "gdp_growth", "unemployment"]
    profile = await EconomicService.get_country_indicators(code, keys)
    ind = profile.indicators
    categories: List[Dict[str, Any]] = []

    def measured(cat_id: str, label: str, score: Optional[float], evidence: List[Dict[str, Any]], explanation: str):
        categories.append({
            "id": cat_id, "label": label, "basis": "measured" if score is not None else "unavailable",
            "score": _clamp(score) if score is not None else None,
            "band": _band(score) if score is not None else None,
            "explanation": explanation if score is not None else "Source data unavailable; not scored.",
            "evidence": evidence,
        })

    def ev(key: str) -> Dict[str, Any]:
        item = ind.get(key)
        if item is None:
            return {"indicator": key, "value": None}
        return {"indicator": item.indicator_name, "value": item.value, "period": item.year,
                "source": item.source, "source_url": item.source_url, "status": item.data_status}

    # 1-4: governance (WGI score 0-100, higher = better → risk = 100 - score)
    for cat_id, (key, label) in WGI_KEYS.items():
        item = ind.get(key)
        val = item.value if item is not None else None
        measured(cat_id, f"{label} risk", None if val is None else 100 - val, [ev(key)],
                 f"100 minus the World Bank WGI {label.lower()} score ({val:.1f}/100)." if val is not None else "")

    # 5: macroeconomic — inflation distance from 2% plus growth shortfall
    inf = ind.get("inflation").value if ind.get("inflation") else None
    gro = ind.get("gdp_growth").value if ind.get("gdp_growth") else None
    if inf is not None and gro is not None:
        score = min(60, abs(inf - 2.0) * 8) + min(40, max(0.0, 2.5 - gro) * 10)
        measured("macroeconomic", "Macroeconomic risk", score, [ev("inflation"), ev("gdp_growth")],
                 f"Inflation {inf:.1f}% (penalty 8 pts per point from 2%, max 60) + growth {gro:.1f}% "
                 f"(10 pts per point below 2.5%, max 40).")
    else:
        measured("macroeconomic", "Macroeconomic risk", None, [ev("inflation"), ev("gdp_growth")], "")

    # 6: currency — annualised FX volatility vs home currency
    home = (plan_inputs.get("home_currency") or "INR").upper()
    fx = await fx_volatility(code, home)
    if fx.get("available"):
        vol = fx["annualised_vol_pct"]
        measured("currency", "Currency risk", vol * 6, [{"indicator": "Annualised FX volatility", "value": vol,
                                                         "period": fx.get("period"), "source": "European Central Bank via Frankfurter",
                                                         "note": fx["note"]}],
                 f"Annualised volatility {vol:.2f}% × 6 (≈ a 16.7% volatility scores 100).")
    else:
        measured("currency", "Currency risk", None, [{"indicator": "FX volatility", "note": fx.get("note")}], "")

    # 7: labour market — rule-based: foreign hires share + measured unemployment as context
    foreign_share = float(plan_inputs.get("foreign_hire_share") or 0.0)
    unemp = ind.get("unemployment").value if ind.get("unemployment") else None
    lab_score = 20 + foreign_share * 50 + (10 if unemp is not None and unemp < 3 else 0)
    categories.append({
        "id": "labour", "label": "Labour & work-permit risk", "basis": "rule_based", "score": _clamp(lab_score),
        "band": _band(lab_score),
        "explanation": (f"Rule: base 20 + 50 × share of roles planned as foreign hires ({foreign_share:.0%})"
                        + (" + 10 for a tight labour market (unemployment < 3%)." if unemp is not None and unemp < 3 else ".")),
        "evidence": [ev("unemployment"), {"indicator": "Foreign-hire share (plan input)", "value": foreign_share}],
    })

    # 8: execution — rule-based: budget per planned hire and timeline
    budget = float(plan_inputs.get("budget_usd") or 0.0)
    hires = max(1, int(plan_inputs.get("headcount") or 1))
    months = int(plan_inputs.get("timeline_months") or 6)
    per_hire = budget / hires
    exe = 30 + (30 if per_hire < 20000 else 15 if per_hire < 50000 else 0) + (25 if months <= 3 else 10 if months <= 6 else 0)
    categories.append({
        "id": "execution", "label": "Execution risk", "basis": "rule_based", "score": _clamp(exe), "band": _band(exe),
        "explanation": (f"Rule: base 30; budget per planned hire ${per_hire:,.0f} "
                        f"(+30 below $20k, +15 below $50k); timeline {months} months (+25 if ≤3, +10 if ≤6)."),
        "evidence": [{"indicator": "Budget (USD, plan input)", "value": budget},
                     {"indicator": "Planned headcount", "value": hires},
                     {"indicator": "Timeline months", "value": months}],
    })

    scored = [c for c in categories if c["score"] is not None]
    overall = round(sum(c["score"] for c in scored) / len(scored), 1) if scored else None
    return {
        "country_code": code,
        "method_version": METHOD_VERSION,
        "overall_score": overall,
        "overall_band": _band(overall) if overall is not None else None,
        "measured_categories": sum(1 for c in categories if c["basis"] == "measured"),
        "rule_based_categories": sum(1 for c in categories if c["basis"] == "rule_based"),
        "categories": categories,
        "note": "Overall score is the unweighted mean of scored categories. Measured = published data; "
                "rule-based = documented rules applied to your plan inputs.",
    }
