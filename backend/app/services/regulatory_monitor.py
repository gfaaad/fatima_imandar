"""Regulatory change monitoring and official-source corpus ingestion.

For each registered official source:
  fetch → extract main text → normalise → SHA-256
  * unchanged hash  → record the check, nothing else
  * first version   → store it as the baseline (no "change" is claimed)
  * new hash        → store the version, compute a line diff, optionally ask
                      Gemini for a summary (labelled as AI-generated), record a
                      regulatory_changes row and notify members of workspaces
                      whose plans target that country.
Each stored version is also written to RAG/documents/<CC>/ with its URL and
retrieval date, and the country's vector collection is rebuilt, so the assistant
answers from the same official text the monitor tracks.
"""

from __future__ import annotations

import difflib
import hashlib
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.expansion_plan import ExpansionPlan
from app.models.platform import (
    Notification,
    RegulatoryChange,
    RegulatoryDocumentVersion,
    RegulatorySource,
    WorkspaceMember,
)
from app.services import rag_service

logger = logging.getLogger("argus.services.regmonitor")

USER_AGENT = "ARGUS-regulatory-monitor/1.0 (+https://github.com/; planning research)"

# Official sources (government portals and official law publications). The German
# statutes are the Federal Ministry of Justice's official English translations,
# which the ministry notes may lag behind amendments; that caveat is stored with them.
DEFAULT_SOURCES: List[Dict[str, Any]] = [
    # Singapore
    {"country_code": "SG", "authority": "IRAS", "category": "tax", "title": "Basics of Corporate Income Tax",
     "url": "https://www.iras.gov.sg/taxes/corporate-income-tax/basics-of-corporate-income-tax"},
    {"country_code": "SG", "authority": "Ministry of Manpower", "category": "immigration", "title": "Employment Pass eligibility",
     "url": "https://www.mom.gov.sg/passes-and-permits/employment-pass/eligibility"},
    {"country_code": "SG", "authority": "ACRA", "category": "company_law", "title": "Setting up a foreign business in Singapore",
     "url": "https://www.acra.gov.sg/register/foreign-business/"},
    # United Arab Emirates
    {"country_code": "AE", "authority": "UAE Government Portal (u.ae)", "category": "tax", "title": "Corporate tax",
     "url": "https://u.ae/en/information-and-services/finance-and-investment/taxation/corporate-tax"},
    {"country_code": "AE", "authority": "UAE Government Portal (u.ae) / UAE Data Office", "category": "data_protection",
     "title": "Data protection laws", "url": "https://u.ae/en/about-the-uae/digital-uae/data/data-protection-laws"},
    {"country_code": "AE", "authority": "UAE Government Portal (u.ae)", "category": "immigration",
     "title": "Residence visa for working in the UAE",
     "url": "https://u.ae/en/information-and-services/visa-and-emirates-id/residence-visas/residence-visa-for-working-in-the-uae"},
    {"country_code": "AE", "authority": "Federal Tax Authority", "category": "tax", "title": "Corporate Tax (FTA)",
     "url": "https://tax.gov.ae/en/taxes/corporate.tax.aspx"},
    # Germany
    {"country_code": "DE", "authority": "Federal Ministry of Justice (official English translation)", "category": "company_law",
     "title": "Limited Liability Companies Act (GmbHG)", "url": "https://www.gesetze-im-internet.de/englisch_gmbhg/englisch_gmbhg.html"},
    {"country_code": "DE", "authority": "Federal Ministry of Justice (official English translation)", "category": "labour",
     "title": "Minimum Wage Act (MiLoG)", "url": "https://www.gesetze-im-internet.de/englisch_milog/englisch_milog.html"},
    {"country_code": "DE", "authority": "Federal Ministry of Justice (official English translation)", "category": "data_protection",
     "title": "Federal Data Protection Act (BDSG)", "url": "https://www.gesetze-im-internet.de/englisch_bdsg/englisch_bdsg.html"},
    {"country_code": "DE", "authority": "Federal Ministry of Justice (official English translation)", "category": "immigration",
     "title": "Residence Act (AufenthG)", "url": "https://www.gesetze-im-internet.de/englisch_aufenthg/englisch_aufenthg.html"},
    {"country_code": "DE", "authority": "Federal Ministry of Justice", "category": "tax",
     "title": "Corporate Income Tax Act §23 — tax rate (German original)", "url": "https://www.gesetze-im-internet.de/kstg_1977/__23.html"},
    {"country_code": "DE", "authority": "Federal Ministry of Labour and Social Affairs", "category": "labour",
     "title": "General statutory minimum wage", "url": "https://www.bmas.de/EN/Labour/Minimum-Wage/minimum-wage.html"},
    {"country_code": "DE", "authority": "Germany Trade & Invest (federal agency)", "category": "tax",
     "title": "The German tax system", "url": "https://www.gtai.de/en/invest/investment-guide/the-tax-system"},
]

# Responses that are bot walls, not content; never stored as a "version".
_BLOCK_MARKERS = ("verifying your browser", "unusual traffic", "we apologize for the inconvenience",
                  "sicherheitsüberprüfung", "access denied")
MIN_CONTENT_CHARS = 300


def seed_sources(db: Session) -> int:
    existing = set(db.scalars(select(RegulatorySource.url)).all())
    added = 0
    for s in DEFAULT_SOURCES:
        if s["url"] not in existing:
            db.add(RegulatorySource(**s, check_interval_hours=24))
            added += 1
    if added:
        db.commit()
    return added


def extract_text(html: str | bytes, charset: Optional[str] = None) -> str:
    """Readable text. Pass bytes so a charset declared only inside the page is honoured."""
    soup = BeautifulSoup(html, "html.parser", from_encoding=charset if isinstance(html, bytes) else None)
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "form", "svg", "iframe"]):
        tag.decompose()
    root = soup.find("main") or soup.find(id=re.compile("content|main", re.I)) or soup.body or soup
    lines = []
    for block in root.get_text("\n").splitlines():
        line = re.sub(r"\s+", " ", block).strip()
        if line:
            lines.append(line)
    # Collapse consecutive duplicates (menus repeated in markup).
    out: List[str] = []
    for line in lines:
        if not out or out[-1] != line:
            out.append(line)
    return "\n".join(out)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fetch_source(url: str) -> Dict[str, Any]:
    try:
        with httpx.Client(timeout=30, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            r = client.get(url)
    except Exception as exc:
        return {"ok": False, "error": f"network:{type(exc).__name__}"}
    if r.status_code != 200:
        return {"ok": False, "error": f"http:{r.status_code}", "status": r.status_code}
    if "html" not in r.headers.get("content-type", "html"):
        return {"ok": False, "error": "unsupported_content_type", "status": r.status_code}
    text = extract_text(r.content, r.charset_encoding)
    low = text[:600].lower()
    if len(text) < MIN_CONTENT_CHARS or any(m in low for m in _BLOCK_MARKERS):
        return {"ok": False, "error": "no_content_or_bot_wall", "status": r.status_code}
    return {"ok": True, "text": text, "status": r.status_code, "bytes": len(r.content)}


def _summarise_change(source: RegulatorySource, diff_excerpt: str) -> tuple[Optional[str], Optional[str]]:
    if not settings.GEMINI_API_KEY or not diff_excerpt:
        return None, None
    prompt = (f"Official source: {source.title} ({source.authority}, {source.country_code}).\n"
              f"Below is a line diff of the page text ('-' removed, '+' added).\n\n{diff_excerpt[:6000]}\n\n"
              "In at most 4 bullet points, state only what changed according to the diff. If the change is "
              "cosmetic (dates, navigation, formatting), say so. Do not speculate beyond the diff.")
    text, model, _ = rag_service._generate_with_gemini(prompt)
    return text, model


def _notify_change(db: Session, source: RegulatorySource, change: RegulatoryChange) -> int:
    cc = source.country_code
    ws_ids = set(db.scalars(select(ExpansionPlan.workspace_id).where(
        ExpansionPlan.workspace_id.is_not(None), ExpansionPlan.target_country_code == cc)).all())
    if not ws_ids:
        return 0
    users = set(db.scalars(select(WorkspaceMember.user_id).where(WorkspaceMember.workspace_id.in_(ws_ids))).all())
    for uid in users:
        db.add(Notification(
            user_id=uid, category="regulatory_change", severity="warning",
            title=f"{cc}: change detected in “{source.title}”",
            message=(f"{source.authority} page changed (+{change.added_lines}/−{change.removed_lines} lines). "
                     "Review the change before relying on earlier guidance."),
            link=source.url, entity_type="regulatory_change", entity_id=str(change.id),
            dedupe_key=f"regchange:{change.id}",
        ))
    return len(users)


def _write_corpus_file(source: RegulatorySource, text: str, fetched_at: datetime) -> None:
    folder = rag_service.DOCUMENTS_DIR / source.country_code
    folder.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", source.title).strip("_")[:80]
    header = (f"TITLE: {source.title}\nSOURCE_URL: {source.url}\nAUTHORITY: {source.authority}\n"
              f"RETRIEVED_AT: {fetched_at.date().isoformat()}\n---\n")
    (folder / f"{slug}.txt").write_text(header + text, encoding="utf-8")


def check_source(db: Session, source: RegulatorySource, reindex: bool = True) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    res = fetch_source(source.url)
    source.last_checked_at = now
    if not res["ok"]:
        source.last_status = f"error:{res['error']}"
        db.commit()
        return {"source": source.title, "status": source.last_status}

    text = res["text"]
    digest = _hash(text)
    if digest == source.last_content_hash:
        source.last_status = "unchanged"
        db.commit()
        return {"source": source.title, "status": "unchanged"}

    previous = db.scalars(select(RegulatoryDocumentVersion).where(RegulatoryDocumentVersion.source_id == source.id)
                          .order_by(RegulatoryDocumentVersion.fetched_at.desc()).limit(1)).first()
    version = db.scalars(select(RegulatoryDocumentVersion).where(
        RegulatoryDocumentVersion.source_id == source.id, RegulatoryDocumentVersion.content_hash == digest)).first()
    if version is None:
        version = RegulatoryDocumentVersion(source_id=source.id, content_hash=digest, content_text=text,
                                            http_status=res["status"], byte_size=res["bytes"], fetched_at=now)
        db.add(version)
        db.flush()

    outcome = "baseline"
    notified = 0
    # Text stored before page charsets were honoured holds replacement characters; re-reading it
    # correctly is a repair on our side, not a change by the authority, so nobody is alerted.
    repaired = previous is not None and "\ufffd" in previous.content_text and "\ufffd" not in text
    if previous is not None and previous.content_hash != digest and not repaired:
        diff = list(difflib.unified_diff(previous.content_text.splitlines(), text.splitlines(), lineterm="", n=1))
        added = sum(1 for d in diff if d.startswith("+") and not d.startswith("+++"))
        removed = sum(1 for d in diff if d.startswith("-") and not d.startswith("---"))
        excerpt = "\n".join(d for d in diff if not d.startswith(("+++", "---")))[:8000]
        summary, model = _summarise_change(source, excerpt)
        change = RegulatoryChange(source_id=source.id, previous_version_id=previous.id, new_version_id=version.id,
                                  added_lines=added, removed_lines=removed, diff_excerpt=excerpt,
                                  ai_summary=summary, ai_model=model, detected_at=now)
        db.add(change)
        db.flush()
        notified = _notify_change(db, source, change)
        outcome = "changed"

    source.last_content_hash = digest
    source.last_status = outcome
    db.commit()
    _write_corpus_file(source, text, now)
    if reindex:
        index_country(source.country_code)
    return {"source": source.title, "status": outcome, "notified_users": notified}


def index_country(country_code: str) -> int:
    """Rebuild the country's vector collection from its documents. Returns chunk count."""
    corpus = rag_service.CORPORA[country_code]
    chunks = rag_service.iter_corpus_chunks(country_code)
    model = rag_service._get_embedding_model()
    client = rag_service._get_chroma_client()
    if model is None or client is None or not chunks:
        return 0
    try:
        client.delete_collection(corpus.collection)
    except Exception:
        pass
    col = client.create_collection(corpus.collection, metadata={"hnsw:space": "cosine"})
    texts = [f"{c['section']}\n{c['text']}" for c in chunks]
    embeddings = model.encode(texts, normalize_embeddings=True, batch_size=64).tolist()
    col.add(
        ids=[f"{country_code}-{i}" for i in range(len(chunks))],
        documents=[c["text"] for c in chunks],
        embeddings=embeddings,
        metadatas=[{k: (c.get(k) or "") for k in ("source", "document_title", "section", "source_url", "authority", "retrieved_at")}
                   | {"chunk_id": c["chunk_id"], "country": country_code} for c in chunks],
    )
    rag_service.reset_collection_cache(country_code)
    logger.info("Indexed %d chunks for %s", len(chunks), country_code)
    return len(chunks)


def check_all(db: Session, only_due: bool = True, country_code: Optional[str] = None) -> List[Dict[str, Any]]:
    seed_sources(db)
    now = datetime.now(timezone.utc)
    stmt = select(RegulatorySource).where(RegulatorySource.active.is_(True))
    if country_code:
        stmt = stmt.where(RegulatorySource.country_code == country_code.upper())
    results, touched = [], set()
    for src in db.scalars(stmt).all():
        last = src.last_checked_at
        if last is not None and last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        if only_due and last is not None and last + timedelta(hours=src.check_interval_hours) > now:
            continue
        r = check_source(db, src, reindex=False)
        results.append(r)
        if r["status"] in ("baseline", "changed"):
            touched.add(src.country_code)
    for cc in touched:
        index_country(cc)
    return results


def _scheduled_check() -> None:
    from app.db.session import get_session_factory
    from app.db.schema_guard import schema_status
    from app.db.session import get_engine

    factory = get_session_factory()
    if factory is None or not schema_status(get_engine())[0]:
        return
    with factory() as db:
        try:
            results = check_all(db, only_due=True)
            if results:
                logger.info("Regulatory check: %s", results)
        except Exception:
            logger.exception("Scheduled regulatory check failed")


try:
    from app.services.scheduler import register_job

    register_job("regulatory_monitor", _scheduled_check, minutes=60)
except Exception:  # pragma: no cover
    pass
