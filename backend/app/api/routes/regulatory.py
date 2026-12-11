"""Regulatory RAG routes.

- POST /api/v1/regulatory/query     grounded, cited answer for one jurisdiction
- GET  /api/v1/regulatory/coverage  which jurisdictions have indexed official sources
"""

import logging
from typing import List

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from app.core.auth import Principal, get_principal, require_session
from app.schemas.regulatory import (
    RegulatoryCoverageItem,
    RegulatoryQueryRequest,
    RegulatoryQueryResponse,
)
from app.services import rag_service

logger = logging.getLogger("argus.api.regulatory")

router = APIRouter(prefix="/regulatory", tags=["Regulatory RAG"])


@router.post("/query", response_model=RegulatoryQueryResponse, summary="Query the regulatory knowledge base",
             dependencies=[Depends(require_session)])  # spends Gemini quota
async def query_regulatory(payload: RegulatoryQueryRequest) -> RegulatoryQueryResponse:
    # Embedding + Gemini calls are blocking; keep them off the event loop.
    result = await run_in_threadpool(
        rag_service.query_regulatory_assistant,
        payload.query,
        payload.country_code,
        payload.top_k,
    )
    return RegulatoryQueryResponse(**result)


@router.get("/coverage", response_model=List[RegulatoryCoverageItem], summary="Indexed jurisdictions")
async def regulatory_coverage() -> List[RegulatoryCoverageItem]:
    return [RegulatoryCoverageItem(**item) for item in await run_in_threadpool(rag_service.coverage)]


# ----------------------------------------------------------------------------- change monitoring
import uuid as _uuid  # noqa: E402
from datetime import datetime as _dt, timezone as _tz  # noqa: E402
from typing import Literal, Optional  # noqa: E402

from pydantic import BaseModel  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.errors import NotFoundError  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.models.platform import RegulatoryChange, RegulatorySource  # noqa: E402
from app.services import regulatory_monitor  # noqa: E402


def _require_admin(principal: Principal) -> None:
    if not principal.is_dev:
        principal.require_active_workspace("admin")


@router.get("/sources", summary="Monitored official sources and their last check")
def list_sources(db: Session = Depends(get_db), principal: Principal = Depends(get_principal)):
    regulatory_monitor.seed_sources(db)
    rows = db.scalars(select(RegulatorySource).order_by(RegulatorySource.country_code, RegulatorySource.title)).all()
    return [{"id": str(s.id), "country_code": s.country_code, "authority": s.authority, "title": s.title, "url": s.url,
             "category": s.category, "active": s.active, "check_interval_hours": s.check_interval_hours,
             "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
             "last_status": s.last_status} for s in rows]


@router.post("/sources/check", summary="Check sources now (admin)")
async def check_sources_now(country_code: Optional[str] = None, only_due: bool = False,
                            db: Session = Depends(get_db), principal: Principal = Depends(get_principal)):
    _require_admin(principal)
    results = await run_in_threadpool(regulatory_monitor.check_all, db, only_due, country_code)
    return {"checked": len(results), "results": results, "coverage": rag_service.coverage()}


@router.get("/changes", summary="Detected regulatory changes (newest first)")
def list_changes(country_code: Optional[str] = None, limit: int = 50,
                 db: Session = Depends(get_db), principal: Principal = Depends(get_principal)):
    stmt = select(RegulatoryChange, RegulatorySource).join(RegulatorySource, RegulatorySource.id == RegulatoryChange.source_id)
    if country_code:
        stmt = stmt.where(RegulatorySource.country_code == country_code.upper())
    rows = db.execute(stmt.order_by(RegulatoryChange.detected_at.desc()).limit(min(limit, 200))).all()
    return [{"id": str(c.id), "detected_at": c.detected_at.isoformat(), "country_code": s.country_code,
             "source_title": s.title, "authority": s.authority, "url": s.url,
             "added_lines": c.added_lines, "removed_lines": c.removed_lines, "diff_excerpt": c.diff_excerpt,
             "ai_summary": c.ai_summary, "ai_model": c.ai_model, "review_status": c.review_status} for c, s in rows]


class ChangeReview(BaseModel):
    status: Literal["confirmed", "dismissed"]


@router.post("/changes/{change_id}/review", summary="Confirm or dismiss a detected change (admin)")
def review_change(change_id: _uuid.UUID, body: ChangeReview, db: Session = Depends(get_db),
                  principal: Principal = Depends(get_principal)):
    _require_admin(principal)
    change = db.get(RegulatoryChange, change_id)
    if change is None:
        raise NotFoundError("Change not found.")
    change.review_status = body.status
    change.reviewed_by = None if principal.is_dev else principal.user_id
    change.reviewed_at = _dt.now(_tz.utc)
    db.commit()
    return {"id": str(change.id), "review_status": change.review_status}
