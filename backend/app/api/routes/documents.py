"""Document upload, extraction and review."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import Principal, get_principal
from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.db.session import get_db
from app.models.platform import UploadedDocument
from app.services import document_service
from app.services.access import plan_for
from app.services.audit_service import record_audit

router = APIRouter(prefix="/documents", tags=["Documents"])


def _out(d: UploadedDocument, with_text: bool = False) -> Dict[str, Any]:
    out = {"id": str(d.id), "persisted": True, "filename": d.filename, "content_type": d.content_type, "byte_size": d.byte_size,
           "status": d.status, "extraction_method": d.extraction_method, "page_count": d.page_count,
           "plan_id": str(d.plan_id) if d.plan_id else None, "extraction": d.extraction, "error": d.error,
           "created_at": d.created_at.isoformat(), "reviewed_at": d.reviewed_at.isoformat() if d.reviewed_at else None}
    if with_text:
        out["extracted_text"] = (d.extracted_text or "")[:50000]
    return out


def _workspace_for_upload(db: Session, principal: Principal, plan_id: Optional[uuid.UUID]) -> Optional[uuid.UUID]:
    if plan_id is not None:
        plan = plan_for(db, principal, plan_id, "analyst")
        if plan.workspace_id is not None:
            return plan.workspace_id
    return principal.require_active_workspace("analyst")


@router.post("", summary="Upload a PDF, DOCX or TXT and extract proposed plan fields")
async def upload_document(request: Request, file: UploadFile = File(...), plan_id: Optional[uuid.UUID] = Form(None),
                          db: Session = Depends(get_db), principal: Principal = Depends(get_principal)):
    limit = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise AppError(f"File exceeds {settings.MAX_UPLOAD_MB} MB.", 413, "file_too_large")
    if not content:
        raise AppError("The file is empty.", 400, "empty_file")
    filename = (file.filename or "document").replace("\\", "/").split("/")[-1][:200]
    mime = document_service.detect_type(filename, content)
    if mime is None:
        raise AppError("Only PDF, DOCX and UTF-8 TXT files are accepted (type is checked from file content).", 415, "unsupported_type")
    workspace_id = _workspace_for_upload(db, principal, plan_id)
    if workspace_id is None:
        # No workspace (sign-in not configured / unclaimed legacy data): extract for preview, store nothing.
        try:
            text, method, pages, warning = await run_in_threadpool(document_service.extract_text, mime, content)
        except ValueError as exc:
            raise AppError(str(exc)[:300], 422, "extraction_failed")
        proposals = await run_in_threadpool(document_service.propose_fields, text)
        if warning:
            proposals["warning"] = warning
        return {"id": None, "persisted": False, "filename": filename, "content_type": mime, "byte_size": len(content),
                "status": "extracted", "extraction_method": method, "page_count": pages, "extraction": proposals,
                "extracted_text": text[:50000],
                "note": "Not stored: no workspace. Enable sign-in and run 0003_claim_legacy_data.sql to keep documents."}

    digest = document_service.sha256(content)
    folder = settings.upload_path / str(workspace_id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{digest}.{document_service.ALLOWED[mime][0]}"
    if not path.exists():
        path.write_bytes(content)

    doc = UploadedDocument(workspace_id=workspace_id, plan_id=plan_id, uploaded_by=None if principal.is_dev else principal.user_id,
                           filename=filename, content_type=mime, byte_size=len(content), sha256=digest, storage_path=str(path))
    try:
        text, method, pages, warning = await run_in_threadpool(document_service.extract_text, mime, content)
        proposals = await run_in_threadpool(document_service.propose_fields, text)
        if warning:
            proposals["warning"] = warning
        doc.extracted_text, doc.extraction_method, doc.page_count = text, method, pages
        doc.extraction, doc.status = proposals, "extracted"
    except Exception as exc:
        doc.status, doc.error = "failed", str(exc)[:300] if isinstance(exc, ValueError) else "Text extraction failed."
    db.add(doc)
    db.flush()
    record_audit(db, principal, "document.uploaded", "uploaded_document", doc.id, workspace_id,
                 {"filename": {"from": None, "to": filename}, "status": {"from": None, "to": doc.status}},
                 getattr(request.state, "request_id", None))
    db.commit()
    return _out(doc, with_text=True)


def _doc_for(db: Session, principal: Principal, doc_id: uuid.UUID, min_role: str) -> UploadedDocument:
    doc = db.get(UploadedDocument, doc_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    principal.require(doc.workspace_id, min_role)
    return doc


@router.get("", summary="Documents in the active workspace")
def list_documents(plan_id: Optional[uuid.UUID] = None, db: Session = Depends(get_db),
                   principal: Principal = Depends(get_principal)):
    stmt = select(UploadedDocument)
    if not principal.is_dev:
        stmt = stmt.where(UploadedDocument.workspace_id.in_(principal.workspace_ids))
    if plan_id:
        stmt = stmt.where(UploadedDocument.plan_id == plan_id)
    return [_out(d) for d in db.scalars(stmt.order_by(UploadedDocument.created_at.desc()).limit(100)).all()]


@router.get("/{doc_id}", summary="Document with extracted text")
def get_document(doc_id: uuid.UUID, db: Session = Depends(get_db), principal: Principal = Depends(get_principal)):
    return _out(_doc_for(db, principal, doc_id, "viewer"), with_text=True)


class ReviewDecision(BaseModel):
    decision: str  # "applied" | "rejected"
    accepted_fields: Dict[str, Any] = {}


@router.post("/{doc_id}/review", summary="Record the reviewer's decision (fields are applied by the client via the plan snapshot)")
def review_document(doc_id: uuid.UUID, body: ReviewDecision, request: Request, db: Session = Depends(get_db),
                    principal: Principal = Depends(get_principal)):
    doc = _doc_for(db, principal, doc_id, "analyst")
    if body.decision not in ("applied", "rejected"):
        raise AppError("decision must be 'applied' or 'rejected'.", 422, "validation_error")
    proposed = (doc.extraction or {}).get("fields", {})
    unknown = set(body.accepted_fields) - set(proposed)
    if unknown:
        raise AppError(f"Fields not proposed by the extraction: {sorted(unknown)}", 422, "validation_error")
    doc.status = body.decision
    doc.reviewed_by = None if principal.is_dev else principal.user_id
    doc.reviewed_at = datetime.now(timezone.utc)
    doc.extraction = {**(doc.extraction or {}), "accepted_fields": body.accepted_fields}
    record_audit(db, principal, f"document.{body.decision}", "uploaded_document", doc.id, doc.workspace_id,
                 {k: {"from": None, "to": v} for k, v in body.accepted_fields.items()},
                 getattr(request.state, "request_id", None))
    db.commit()
    return _out(doc)
