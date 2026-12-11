"""Plan reports (PDF / CSV)."""

import hashlib
import logging
import re
import uuid
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_principal
from app.core.config import settings
from app.db.session import get_db
from app.models.platform import RegulatorySource, Report, RiskAssessment, SimulationRun
from app.services.access import plan_for
from app.services.audit_service import record_audit
from app.services.economic_service import EconomicService
from app.services.plan_service import PlanService
from app.services.report_service import COUNTRY_NAMES, build_csv, build_pdf

logger = logging.getLogger("argus.api.reports")

router = APIRouter(prefix="/plans/{plan_id}", tags=["Reports"])


async def _world_bank() -> Optional[Dict[str, Any]]:
    """Indicators for the comparison section. A World Bank outage must not block the report."""
    try:
        return (await EconomicService.compare_countries(list(COUNTRY_NAMES))).countries
    except Exception as exc:
        logger.warning("Report indicators unavailable: %s", type(exc).__name__)
        return None


def _latest_per_country(rows) -> Dict[str, Any]:
    latest: Dict[str, Any] = {}
    for row in rows:  # newest first
        latest.setdefault(row.country_code, row)
    return latest


@router.get("/report", summary="Download a PDF or CSV report for the plan")
def download_report(plan_id: uuid.UUID, request: Request, format: Literal["pdf", "csv"] = "pdf",
                    db: Session = Depends(get_db), principal: Principal = Depends(get_principal),
                    indicators: Optional[Dict[str, Any]] = Depends(_world_bank)) -> Response:
    plan_for(db, principal, plan_id, "viewer")
    plan = PlanService.get_by_id(db, plan_id, load_relations=True)
    risks = _latest_per_country(db.scalars(select(RiskAssessment).where(RiskAssessment.plan_id == plan_id)
                                           .order_by(RiskAssessment.created_at.desc()).limit(100)))
    sims = _latest_per_country(db.scalars(select(SimulationRun).where(SimulationRun.plan_id == plan_id)
                                          .order_by(SimulationRun.created_at.desc()).limit(100)))
    target = (plan.target_country_code or "").strip().upper()
    # The detail sections describe the plan's target country, not whichever country ran last.
    risk_row, sim_row = risks.get(target), sims.get(target)
    selected = [c for c in ((plan.profile_data or {}).get("selectedCountries") or []) if c in COUNTRY_NAMES]
    sources = db.scalars(select(RegulatorySource).where(RegulatorySource.country_code == target, RegulatorySource.active)
                         .order_by(RegulatorySource.title)).all()
    evidence = {
        "countries": list(dict.fromkeys([c for c in [target, *selected] if c in COUNTRY_NAMES])),
        "indicators": indicators,
        "risks": {c: r.results for c, r in risks.items()},
        "sims": {c: {"assumptions": s.assumptions, "results": s.results} for c, s in sims.items()},
        "sources": [{"title": s.title, "authority": s.authority, "url": s.url,
                     "checked": s.last_checked_at.strftime("%Y-%m-%d") if s.last_checked_at else None} for s in sources],
    }
    risk = risk_row.results if risk_row else None
    sim = {"seed": sim_row.seed, "assumptions": sim_row.assumptions, "results": sim_row.results} if sim_row else None

    if format == "pdf":
        content = build_pdf(plan, risk, sim, principal.email or "ARGUS user", evidence)
        media = "application/pdf"
    else:
        content = build_csv(plan, risk, sim, evidence)
        media = "text/csv; charset=utf-8"
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", plan.title)[:60] or "plan"
    filename = f"ARGUS_{safe}.{format}"

    if plan.workspace_id is not None:
        digest = hashlib.sha256(content).hexdigest()
        folder = settings.upload_path.parent / "reports" / str(plan.workspace_id)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{digest[:16]}.{format}"
        path.write_bytes(content)
        db.add(Report(workspace_id=plan.workspace_id, plan_id=plan.id, created_by=None if principal.is_dev else principal.user_id,
                      format=format, filename=filename, byte_size=len(content), sha256=digest, storage_path=str(path),
                      parameters={"risk_id": str(risk_row.id) if risk_row else None, "simulation_id": str(sim_row.id) if sim_row else None}))
        record_audit(db, principal, "report.generated", "expansion_plan", plan.id, plan.workspace_id,
                     {"format": {"from": None, "to": format}}, getattr(request.state, "request_id", None))
        db.commit()
    return Response(content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{filename}"'})
