"""Plan reports (PDF / CSV)."""

import hashlib
import re
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_principal
from app.core.config import settings
from app.db.session import get_db
from app.models.platform import Report, RiskAssessment, SimulationRun
from app.services.access import plan_for
from app.services.audit_service import record_audit
from app.services.plan_service import PlanService
from app.services.report_service import build_csv, build_pdf

router = APIRouter(prefix="/plans/{plan_id}", tags=["Reports"])


@router.get("/report", summary="Download a PDF or CSV report for the plan")
def download_report(plan_id: uuid.UUID, request: Request, format: Literal["pdf", "csv"] = "pdf",
                    db: Session = Depends(get_db), principal: Principal = Depends(get_principal)) -> Response:
    plan_for(db, principal, plan_id, "viewer")
    plan = PlanService.get_by_id(db, plan_id, load_relations=True)
    risk_row = db.scalars(select(RiskAssessment).where(RiskAssessment.plan_id == plan_id)
                          .order_by(RiskAssessment.created_at.desc()).limit(1)).first()
    sim_row = db.scalars(select(SimulationRun).where(SimulationRun.plan_id == plan_id)
                         .order_by(SimulationRun.created_at.desc()).limit(1)).first()
    risk = risk_row.results if risk_row else None
    sim = {"seed": sim_row.seed, "assumptions": sim_row.assumptions, "results": sim_row.results} if sim_row else None

    if format == "pdf":
        content = build_pdf(plan, risk, sim, principal.email or "ARGUS user")
        media = "application/pdf"
    else:
        content = build_csv(plan, risk, sim)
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
