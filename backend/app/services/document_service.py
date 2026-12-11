"""Document intelligence: upload → extract text → propose plan fields with evidence → human review → apply.

Nothing extracted is applied automatically. Every proposed field carries the
verbatim quote it came from and how it was found (AI or pattern); fields whose
quote cannot be located in the document text are discarded as unsupported.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from app.services import rag_service

logger = logging.getLogger("argus.services.documents")

ALLOWED = {
    "application/pdf": ("pdf", b"%PDF"),
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ("docx", b"PK\x03\x04"),
    "text/plain": ("txt", None),
}
FIELDS = {
    "company_name": "Legal or trading name of the company",
    "industry": "Industry / sector",
    "headquarters_country": "Country where the company is headquartered",
    "annual_revenue_usd": "Annual revenue converted to USD only if stated in USD (number)",
    "employee_count": "Current number of employees (integer)",
    "target_countries": "Countries the company plans to expand into (list of names)",
    "expansion_budget": "Expansion budget as stated, including currency (string)",
    "timeline": "Planned expansion timeline (string)",
    "roles_to_hire": "Roles the company plans to hire (list of strings)",
}


def detect_type(filename: str, content: bytes) -> Optional[str]:
    lower = filename.lower()
    for mime, (ext, magic) in ALLOWED.items():
        if lower.endswith("." + ext) and (magic is None or content.startswith(magic)):
            if ext == "txt":
                try:
                    content[:4096].decode("utf-8")
                except UnicodeDecodeError:
                    return None
            return mime
    return None


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extract_text(mime: str, content: bytes) -> Tuple[str, str, Optional[int], Optional[str]]:
    """Returns (text, method, page_count, warning)."""
    ext = ALLOWED[mime][0]
    if ext == "txt":
        return content.decode("utf-8", errors="replace"), "plain_text", None, None
    if ext == "docx":
        import docx

        d = docx.Document(io.BytesIO(content))
        parts = [p.text for p in d.paragraphs if p.text.strip()]
        for table in d.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells))
        return "\n".join(parts), "docx", None, None
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            raise ValueError("The PDF is password-protected.")
    pages = [(p.extract_text() or "") for p in reader.pages]
    text = "\n".join(pages)
    warning = None
    method = "pdf_text"
    if len(text.strip()) < 40 * max(1, len(pages)) * 0.2:
        ocr = _try_ocr(content)
        if ocr:
            text, method = ocr, "ocr"
        else:
            warning = ("Little or no text layer was found (likely a scanned PDF). OCR is not available on this "
                       "server (install Tesseract + pytesseract + pdf2image to enable it).")
    return text, method, len(pages), warning


def _try_ocr(content: bytes) -> Optional[str]:
    try:
        import pytesseract
        from pdf2image import convert_from_bytes
    except ImportError:
        return None
    try:
        images = convert_from_bytes(content, dpi=200, first_page=1, last_page=20)
        return "\n".join(pytesseract.image_to_string(img) for img in images)
    except Exception as exc:
        logger.warning("OCR failed: %s", type(exc).__name__)
        return None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _supported(quote: str, text_norm: str) -> bool:
    q = _norm(quote)
    return len(q) >= 3 and q in text_norm


def _pattern_extract(text: str) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    m = re.search(r"(\d[\d,]*)\s+(?:full[- ]time\s+)?(?:employees|staff|people)\b", text, re.I)
    if m:
        out["employee_count"] = {"value": int(m.group(1).replace(",", "")), "quote": m.group(0), "method": "pattern"}
    m = re.search(r"(?:annual\s+)?revenue[^.\n]{0,40}?(?:US\$|USD|\$)\s?([\d.,]+)\s*(million|m|billion|bn|k)?", text, re.I)
    if m:
        mult = {"million": 1e6, "m": 1e6, "billion": 1e9, "bn": 1e9, "k": 1e3}.get((m.group(2) or "").lower(), 1)
        try:
            out["annual_revenue_usd"] = {"value": float(m.group(1).replace(",", "")) * mult, "quote": m.group(0), "method": "pattern"}
        except ValueError:
            pass
    return out


def propose_fields(text: str) -> Dict[str, Any]:
    text_norm = _norm(text)
    proposals: Dict[str, Dict[str, Any]] = {}
    model_used = None
    if text.strip():
        schema = "\n".join(f'- "{k}": {v}' for k, v in FIELDS.items())
        prompt = (
            "Extract business-plan facts from the document below. Return ONLY JSON of the form "
            '{"field": {"value": ..., "quote": "<exact verbatim text from the document>"}}. '
            "Include a field only if the document states it explicitly; the quote must be copied exactly. "
            f"Fields:\n{schema}\n\nDocument:\n{text[:15000]}"
        )
        raw, model_used, _ = rag_service._generate_with_gemini(prompt)
        if raw:
            raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
            try:
                data = json.loads(raw)
                for key, item in (data or {}).items():
                    if key in FIELDS and isinstance(item, dict) and item.get("quote") and item.get("value") not in (None, "", []):
                        proposals[key] = {"value": item["value"], "quote": str(item["quote"])[:500], "method": "ai"}
            except (json.JSONDecodeError, AttributeError):
                logger.info("AI extraction returned non-JSON; using patterns only")
    for key, item in _pattern_extract(text).items():
        proposals.setdefault(key, item)

    accepted, rejected = {}, []
    for key, item in proposals.items():
        if _supported(item["quote"], text_norm):
            accepted[key] = item
        else:
            rejected.append(key)
    return {"fields": accepted, "unsupported_discarded": rejected, "model": model_used,
            "note": "Proposed values require review. Each value is shown with the exact passage it came from."}
