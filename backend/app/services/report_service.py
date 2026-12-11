"""PDF and CSV plan reports. Content comes only from stored plan data and the
latest stored risk assessment / simulation; sections without data say so."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape


def _money(v: Any, cur: str = "") -> str:
    try:
        return f"{cur} {float(v):,.0f}".strip()
    except (TypeError, ValueError):
        return "—"


COUNTRY_NAMES = {"SG": "Singapore", "AE": "United Arab Emirates", "DE": "Germany"}

_COMPARED = ("gdp", "gdp_growth", "gdp_per_capita", "inflation", "unemployment")


def comparison_rows(evidence: Dict[str, Any]) -> List[List[str]]:
    """Header plus one row per metric, for every country in the plan."""
    codes = evidence["countries"]
    rows = [["Measure", *(COUNTRY_NAMES[c] for c in codes)]]
    profiles = evidence.get("indicators") or {}
    for key in _COMPARED:
        cells, label = [], key
        for code in codes:
            item = profiles[code].indicators.get(key) if code in profiles else None
            if item is not None:
                label = item.indicator_name
            cells.append(f"{item.formatted_value} ({item.year})" if item is not None and item.value is not None else "Unavailable")
        rows.append([f"{label} (World Bank)", *cells])
    risks, sims = evidence["risks"], evidence["sims"]
    rows.append(["Overall risk, 0-100 (lower is better)",
                 *(f"{risks[c]['overall_score']} ({risks[c]['overall_band']})" if c in risks else "Not assessed" for c in codes)])
    rows.append(["First-year cost, P50 of simulation",
                 *(_money(sims[c]["results"]["p50"], sims[c]["assumptions"].get("currency", "")) if c in sims else "Not simulated"
                   for c in codes)])
    return rows


def evidence_summary(evidence: Dict[str, Any]) -> List[str]:
    """Plain statements read off the stored results. No statement without data behind it."""
    out = []
    codes = evidence["countries"]
    risks = {c: evidence["risks"][c]["overall_score"] for c in codes
             if c in evidence["risks"] and evidence["risks"][c].get("overall_score") is not None}
    if len(risks) > 1:
        best = min(risks, key=risks.get)
        out.append(f"{COUNTRY_NAMES[best]} has the lowest assessed risk ({risks[best]} of 100) among the {len(risks)} countries assessed.")
    sims = {c: evidence["sims"][c] for c in codes if c in evidence["sims"]}
    if len(sims) > 1 and len({s["assumptions"].get("currency") for s in sims.values()}) == 1:
        best = min(sims, key=lambda c: sims[c]["results"]["p50"])
        out.append(f"{COUNTRY_NAMES[best]} has the lowest median simulated first-year cost among the {len(sims)} countries simulated.")
    for code, s in sims.items():
        if "probability_within_budget" in s["results"]:
            out.append(f"{COUNTRY_NAMES[code]}: {s['results']['probability_within_budget']:.0%} of simulated outcomes stay within the budget.")
    missing = [COUNTRY_NAMES[c] for c in codes if c not in evidence["risks"] or c not in evidence["sims"]]
    if missing:
        out.append(f"Run the risk assessment and cost simulation for {', '.join(missing)} to complete the comparison.")
    return out


class _SafeWriter:
    """CSV writer that stops a spreadsheet from running user text as a formula."""

    def __init__(self, buf):
        self._w = csv.writer(buf)

    def writerow(self, row):
        risky = ("=", "+", "-", "@", "\t", "\r")
        self._w.writerow(["'" + v if isinstance(v, str) and v.startswith(risky) else v for v in row])


def build_csv(plan, risk: Optional[Dict[str, Any]], sim: Optional[Dict[str, Any]],
              evidence: Optional[Dict[str, Any]] = None) -> bytes:
    buf = io.StringIO()
    w = _SafeWriter(buf)
    w.writerow(["section", "field", "value", "detail"])
    w.writerow(["plan", "title", plan.title, ""])
    w.writerow(["plan", "target_country", plan.target_country_code, ""])
    w.writerow(["plan", "budget", plan.budget, plan.currency])
    w.writerow(["plan", "timeline", plan.timeline, ""])
    w.writerow(["company", "name", plan.company.name, ""])
    w.writerow(["company", "headquarters_country", plan.company.headquarters_country, ""])
    w.writerow(["company", "industry", plan.company.industry, ""])
    for k, v in (plan.factor_weights or {}).items():
        w.writerow(["factor_weight", k, v, ""])
    for r in plan.workforce:
        w.writerow(["workforce", r.role_category, r.headcount,
                    f"{r.experience_level or ''} | {r.hiring_preference or ''} | {r.work_mode or ''} | "
                    f"{r.expected_monthly_salary} {(r.currency or '').strip()}/month"])
    if risk:
        w.writerow(["risk", "overall_score", risk.get("overall_score"), f"{risk.get('country_code')} {risk.get('method_version')}"])
        for c in risk.get("categories", []):
            w.writerow(["risk", c["label"], c.get("score"), f"{c['basis']}: {c['explanation']}"])
    if sim:
        res = sim["results"]
        for k in ("p10", "p50", "p90", "mean"):
            w.writerow(["simulation", k, res.get(k), f"seed {sim['seed']}, {res.get('iterations')} iterations, {sim['assumptions'].get('currency')}"])
        if "probability_within_budget" in res:
            w.writerow(["simulation", "probability_within_budget", res["probability_within_budget"], ""])
    if evidence and evidence["countries"]:
        header, *rows = comparison_rows(evidence)
        for row in rows:
            for country, value in zip(header[1:], row[1:]):
                w.writerow(["comparison", row[0], value, country])
        for line in evidence_summary(evidence):
            w.writerow(["evidence_summary", "", line, ""])
        for s in evidence["sources"]:
            w.writerow(["regulatory_source", s["title"], s["url"], f"{s['authority']} | last checked {s['checked'] or 'never'}"])
    return buf.getvalue().encode("utf-8-sig")


def build_pdf(plan, risk: Optional[Dict[str, Any]], sim: Optional[Dict[str, Any]], author: str,
              evidence: Optional[Dict[str, Any]] = None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"ARGUS report — {plan.title}", author=author)
    ss = getSampleStyleSheet()
    body = ss["BodyText"]
    small = ss["BodyText"].clone("small", fontSize=8, leading=10, textColor=colors.HexColor("#555555"))
    h1, h2 = ss["Title"], ss["Heading2"]
    story: List[Any] = []

    def p(text: str, style=body):
        story.append(Paragraph(escape(str(text)), style))

    def table(rows: List[List[Any]], widths=None):
        t = Table([[Paragraph(escape(str(c)), small if i else body) for c in r] for i, r in enumerate(rows)],
                  colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2F7")),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9D1DC")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(t)
        story.append(Spacer(1, 6))

    p(f"Expansion plan: {plan.title}", h1)
    p(f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by {author}", small)
    story.append(Spacer(1, 8))

    p("1. Plan summary", h2)
    table([["Field", "Value"],
           ["Company", plan.company.name], ["Headquarters", plan.company.headquarters_country],
           ["Industry", plan.company.industry], ["Target country", plan.target_country_code or "—"],
           ["Budget", _money(plan.budget, (plan.currency or "").strip())], ["Timeline", plan.timeline or "—"],
           ["Status", getattr(plan, "status", "draft")]], [55 * mm, 115 * mm])

    p("2. Workforce", h2)
    if plan.workforce:
        table([["Role", "Count", "Level", "Hiring", "Mode", "Monthly salary"]] +
              [[r.role_category, r.headcount, r.experience_level or "—", r.hiring_preference or "—", r.work_mode or "—",
                _money(r.expected_monthly_salary, (r.currency or "").strip())] for r in plan.workforce])
    else:
        p("No roles recorded.", small)

    p("3. Risk assessment", h2)
    if risk:
        p(f"{risk['country_code']}: overall {risk.get('overall_score')} / 100 ({risk.get('overall_band')}). "
          f"Method {risk['method_version']}. {risk.get('note', '')}", small)
        table([["Category", "Score", "Basis", "How it was derived"]] +
              [[c["label"], "—" if c.get("score") is None else c["score"], c["basis"].replace("_", "-"), c["explanation"]]
               for c in risk["categories"]], [42 * mm, 14 * mm, 20 * mm, 94 * mm])
    else:
        p("No risk assessment has been run for the target country.", small)

    p("4. Cost simulation (Monte Carlo)", h2)
    if sim:
        res, a = sim["results"], sim["assumptions"]
        cur = a.get("currency", "")
        p(f"{res['iterations']:,} iterations, seed {sim['seed']} (re-running with this seed reproduces the result). "
          f"FX volatility {a.get('fx_volatility_pct')}% ({a.get('fx_volatility_source')}).", small)
        rows = [["Percentile", "First-year cost"], ["P10", _money(res["p10"], cur)], ["P50 (median)", _money(res["p50"], cur)],
                ["P90", _money(res["p90"], cur)]]
        if "probability_within_budget" in res:
            rows.append(["Probability within budget", f"{res['probability_within_budget']:.0%} of {_money(res['budget'], cur)}"])
        table(rows, [60 * mm, 110 * mm])
        table([["Cost line", "Low", "Most likely", "High"]] +
              [[l["name"], _money(l["low"]), _money(l["most_likely"]), _money(l["high"])] for l in a.get("lines", [])])
    else:
        p("No simulation has been run for the target country.", small)

    if evidence and evidence["countries"]:
        p("5. Country comparison", h2)
        table(comparison_rows(evidence))
        p("World Bank values are the latest reported year, shown in brackets.", small)
        p("6. What the stored evidence shows", h2)
        for line in evidence_summary(evidence):
            p(f"• {line}")
        p("7. Official regulatory sources for the target country", h2)
        if evidence["sources"]:
            table([["Source", "Authority", "Link", "Last checked"]] +
                  [[s["title"], s["authority"], s["url"], s["checked"] or "Never"] for s in evidence["sources"]],
                  [50 * mm, 38 * mm, 62 * mm, 20 * mm])
        else:
            p("No monitored sources are registered for this country.", small)

    story.append(Spacer(1, 10))
    p("Sources: World Bank WDI and Worldwide Governance Indicators; European Central Bank reference rates "
      "(via Frankfurter); plan inputs entered by the user. This report supports planning and is not legal, "
      "tax or immigration advice.", small)
    doc.build(story)
    return buf.getvalue()
