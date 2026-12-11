"""ARGUS Regulatory RAG service (multi-country).

Retrieval
---------
* One Chroma collection per jurisdiction (see ``CORPORA``). Embeddings use
  sentence-transformers/all-MiniLM-L6-v2 and the collections are created with
  ``hnsw:space = cosine``, so Chroma returns *cosine distance* ``d = 1 - cos``;
  similarity is therefore ``1 - d`` (not ``1 - d/2``, which inflated scores).
* Passages below ``settings.RAG_MIN_SIMILARITY`` are discarded instead of being
  passed to the generator, so weak matches produce "not covered" rather than a
  confidently wrong answer.
* If the vector store or embedding model is unavailable, a keyword fallback
  searches the same source documents. Its score is the share of the query's
  content words found in a section; it is labelled ``retrieval_method="keyword"``
  and ``score_type="keyword_coverage"`` so it is never presented as cosine similarity.

Generation
----------
* Gemini (``settings.GEMINI_MODEL`` then ``settings.GEMINI_FALLBACK_MODEL``) is
  asked to answer *only* from the numbered excerpts and to cite them as ``[n]``.
  Citations that point at non-existent excerpts are reported, not hidden.
* Without a key, or if every model call fails, the service returns the retrieved
  passages verbatim (extractive "context mode"). Nothing is invented.

Corpus layout
-------------
``RAG/documents/<CC>/*.txt`` files may start with a metadata header::

    TITLE: Federal Decree-Law No. 47 of 2022 on Taxation of Corporations
    SOURCE_URL: https://mof.gov.ae/...
    AUTHORITY: UAE Ministry of Finance
    RETRIEVED_AT: 2026-12-11
    ---

Singapore additionally keeps its legacy single-file guide.
"""

from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger("argus.services.rag")

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BACKEND_DIR.parent
RAG_DIR = ROOT_DIR / "RAG"
DOCUMENTS_DIR = RAG_DIR / "documents"
CHROMA_FOLDER = RAG_DIR / "chroma_db"
SINGAPORE_GUIDE_FILE = DOCUMENTS_DIR / "Singapore_Regulatory_Guide.txt"

EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
TOP_K_DEFAULT = 4

LEGAL_DISCLAIMER = (
    "ARGUS regulatory intelligence is provided for informational and planning purposes only "
    "and does not constitute legal, tax or immigration advice. Verify decisions with the "
    "competent government authority or licensed professional counsel."
)


@dataclass(frozen=True)
class Corpus:
    country_code: str
    country_name: str
    collection: str
    authorities: Tuple[str, ...]
    legacy_files: Tuple[Path, ...] = field(default_factory=tuple)

    @property
    def document_dir(self) -> Path:
        return DOCUMENTS_DIR / self.country_code

    def source_files(self) -> List[Path]:
        files = [p for p in self.legacy_files if p.exists()]
        if self.document_dir.is_dir():
            files.extend(sorted(self.document_dir.glob("*.txt")))
        return files


CORPORA: Dict[str, Corpus] = {
    "SG": Corpus(
        "SG", "Singapore", "singapore_regulations",
        ("ACRA", "IRAS", "MOM", "PDPC", "EDB"),
        legacy_files=(SINGAPORE_GUIDE_FILE,),
    ),
    "AE": Corpus(
        "AE", "United Arab Emirates", "regulations_ae",
        ("UAE Ministry of Economy", "Federal Tax Authority", "MOHRE", "UAE Data Office"),
    ),
    "DE": Corpus(
        "DE", "Germany", "regulations_de",
        ("Bundesministerium der Justiz", "Bundeszentralamt für Steuern", "Bundesagentur für Arbeit", "BfDI"),
    ),
}

_lock = threading.Lock()
_chroma_client = None
_collections: Dict[str, Any] = {}
_embedding_model = None
_embedding_failed = False

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "how",
    "i", "in", "is", "it", "my", "of", "on", "or", "our", "the", "to", "we", "what", "when",
    "which", "who", "with", "need", "must", "should", "there", "this", "that", "into", "about",
}


# --------------------------------------------------------------------------- resources
def _get_embedding_model():
    global _embedding_model, _embedding_failed
    if _embedding_model is None and not _embedding_failed:
        with _lock:
            if _embedding_model is None and not _embedding_failed:
                try:
                    from sentence_transformers import SentenceTransformer

                    _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
                    logger.info("Embedding model %s loaded", EMBEDDING_MODEL_NAME)
                except Exception as exc:  # pragma: no cover - depends on local install
                    logger.warning("Embedding model unavailable, keyword fallback will be used: %s", exc)
                    _embedding_failed = True
    return _embedding_model


def _get_chroma_client():
    global _chroma_client
    if _chroma_client is None and CHROMA_FOLDER.exists():
        with _lock:
            if _chroma_client is None:
                try:
                    import chromadb

                    _chroma_client = chromadb.PersistentClient(path=str(CHROMA_FOLDER))
                except Exception as exc:  # pragma: no cover
                    logger.warning("Chroma client unavailable: %s", exc)
    return _chroma_client


def _get_collection(country_code: str):
    corpus = CORPORA.get(country_code)
    if corpus is None:
        return None
    if country_code in _collections:
        return _collections[country_code]
    client = _get_chroma_client()
    collection = None
    if client is not None:
        try:
            collection = client.get_collection(corpus.collection)
            if collection.count() == 0:
                collection = None
        except Exception:
            collection = None
    # Only a usable handle is remembered: an index that is missing now may be mid-rebuild.
    if collection is not None:
        _collections[country_code] = collection
    return collection


def reset_collection_cache(country_code: Optional[str] = None) -> None:
    """Forget cached collection handles (call after re-indexing)."""
    if country_code:
        _collections.pop(country_code.upper(), None)
    else:
        _collections.clear()


def warm_up() -> Dict[str, Any]:
    """Load the embedding model and open every collection (called at startup in a thread)."""
    model_ok = _get_embedding_model() is not None
    status = {code: (_get_collection(code).count() if _get_collection(code) is not None else 0) for code in CORPORA}
    logger.info("RAG warm-up: embedding_model=%s chunks=%s", model_ok, status)
    return {"embedding_model": model_ok, "indexed_chunks": status}


def coverage() -> List[Dict[str, Any]]:
    """What each jurisdiction can answer from, for the UI and /regulatory/coverage."""
    out = []
    for code, corpus in CORPORA.items():
        collection = _get_collection(code)
        files = corpus.source_files()
        out.append({
            "country_code": code,
            "country_name": corpus.country_name,
            "indexed_chunks": collection.count() if collection is not None else 0,
            "source_documents": len(files),
            "authorities": list(corpus.authorities),
            "available": collection is not None or bool(files),
        })
    return out


def supported_countries() -> List[str]:
    return [c["country_code"] for c in coverage() if c["available"]]


# --------------------------------------------------------------------------- documents
MIN_PREAMBLE_CHARS = 200
_HEADER_KEYS = {"TITLE", "SOURCE_URL", "AUTHORITY", "RETRIEVED_AT", "EFFECTIVE_DATE"}
_SECTION_BANNER = re.compile(r"={10,}\s*\n(\d+\.\s+[^\n]+)\s*\n={10,}")
_URL = re.compile(r"https?://[^\s)\]>\"']+")


def parse_document(path: Path) -> Tuple[Dict[str, str], str]:
    """Split an optional ``KEY: value`` header (terminated by ``---``) from the body."""
    text = path.read_text(encoding="utf-8", errors="replace")
    meta: Dict[str, str] = {}
    lines = text.splitlines()
    for i, line in enumerate(lines[:12]):
        if line.strip() == "---":
            if meta:
                return meta, "\n".join(lines[i + 1:])
            break
        key, sep, value = line.partition(":")
        if sep and key.strip().upper() in _HEADER_KEYS:
            meta[key.strip().upper()] = value.strip()
        elif line.strip():
            break
    return {}, text


def split_sections(body: str, default_title: str) -> List[Tuple[str, str]]:
    """Section-aware split: ``====`` banners (SG guide), then markdown/numbered headings."""
    parts = _SECTION_BANNER.split(body)
    if len(parts) > 1:
        sections = []
        if parts[0].strip():
            sections.append(("Overview", parts[0].strip()))
        for title, content in zip(parts[1::2], parts[2::2]):
            sections.append((title.strip(), content.strip()))
        return sections
    heading = re.compile(r"^(?:#{1,3}\s+|(?:Article|Section|§)\s*\d+[A-Za-z]?\b)", re.M)
    starts = [m.start() for m in heading.finditer(body)]
    if not starts:
        return [(default_title, body.strip())]
    # A page heading alone is not a passage: keep it with the first section it introduces.
    heading_end = starts[0]
    if 0 < heading_end and len(body[:heading_end].strip()) < MIN_PREAMBLE_CHARS:
        starts[0] = 0
    sections = []
    if starts[0] > 0 and body[: starts[0]].strip():
        sections.append((default_title, body[: starts[0]].strip()))
    for a, b in zip(starts, starts[1:] + [len(body)]):
        block = body[a:b].strip()
        title = body[max(a, heading_end):b].strip().splitlines()[0].lstrip("#").strip()[:120]
        if a < heading_end:
            title = f"{default_title}, {title}"
        sections.append((title, block))
    return sections


def chunk_text(text: str, max_chars: int = 1400, overlap: int = 200) -> List[str]:
    """Paragraph-packing chunker with a small character overlap."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: List[str] = []
    current = ""
    for para in paragraphs:
        while len(para) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(para[:max_chars])
            para = para[max_chars - overlap:]
        if len(current) + len(para) + 2 <= max_chars:
            current = f"{current}\n\n{para}" if current else para
        else:
            if current:
                chunks.append(current)
            tail = current[-overlap:] if current else ""
            current = f"{tail}\n\n{para}".strip() if tail else para
    if current:
        chunks.append(current)
    return chunks


def iter_corpus_chunks(country_code: str) -> List[Dict[str, Any]]:
    """All chunks for a jurisdiction with citation metadata (used by indexer and fallback)."""
    corpus = CORPORA[country_code]
    out: List[Dict[str, Any]] = []
    for path in corpus.source_files():
        meta, body = parse_document(path)
        title = meta.get("TITLE") or path.stem.replace("_", " ")
        doc_url = meta.get("SOURCE_URL", "")
        for section, content in split_sections(body, title):
            section_url = (_URL.search(content).group(0) if _URL.search(content) else doc_url).rstrip(".,;")
            for piece in chunk_text(content):
                out.append({
                    "source": path.name,
                    "document_title": title,
                    "section": section,
                    "text": piece,
                    "source_url": section_url or None,
                    "authority": meta.get("AUTHORITY"),
                    "retrieved_at": meta.get("RETRIEVED_AT"),
                })
    for i, chunk in enumerate(out):
        chunk["chunk_id"] = i
    return out


# --------------------------------------------------------------------------- retrieval
def _content_tokens(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOPWORDS and len(t) > 1]


def _keyword_search(country_code: str, query: str, top_k: int) -> List[Dict[str, Any]]:
    q_tokens = set(_content_tokens(query))
    if not q_tokens:
        return []
    scored = []
    for chunk in iter_corpus_chunks(country_code):
        haystack = set(_content_tokens(chunk["section"] + " " + chunk["text"]))
        hits = q_tokens & haystack
        if not hits:
            continue
        score = len(hits) / len(q_tokens)
        scored.append({**chunk, "similarity": round(score, 4),
                       "retrieval_method": "keyword", "score_type": "keyword_coverage"})
    scored.sort(key=lambda c: c["similarity"], reverse=True)
    # Same threshold semantics: require at least half of the content words to match.
    return [c for c in scored if c["similarity"] >= 0.5][:top_k]


def _vector_search(country_code: str, query: str, top_k: int) -> Optional[List[Dict[str, Any]]]:
    collection = _get_collection(country_code)
    model = _get_embedding_model()
    if collection is None or model is None:
        return None
    try:
        embedding = model.encode([query], normalize_embeddings=True).tolist()
        ask = dict(query_embeddings=embedding, n_results=top_k, include=["documents", "metadatas", "distances"])
        try:
            res = collection.query(**ask)
        except Exception:
            # The index may have been rebuilt since this handle was opened; reopen it once.
            reset_collection_cache(country_code)
            collection = _get_collection(country_code)
            if collection is None:
                raise
            res = collection.query(**ask)
    except Exception as exc:
        logger.warning("Vector query failed for %s, using keyword fallback: %s", country_code, exc)
        return None
    chunks = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        meta = meta or {}
        similarity = max(0.0, min(1.0, 1.0 - float(dist)))
        chunks.append({
            "source": meta.get("source", ""),
            "document_title": meta.get("document_title") or meta.get("source", ""),
            "section": meta.get("section", ""),
            "chunk_id": int(meta.get("chunk_id", 0)),
            "text": (doc or "").strip(),
            "source_url": meta.get("source_url") or None,
            "authority": meta.get("authority") or None,
            "retrieved_at": meta.get("retrieved_at") or None,
            "similarity": round(similarity, 4),
            "retrieval_method": "vector",
            "score_type": "cosine_similarity",
        })
    return chunks


def retrieve_regulatory_chunks(query: str, country_code: str = "SG",
                               top_k: int = TOP_K_DEFAULT) -> List[Dict[str, Any]]:
    """Top passages above the similarity threshold for one jurisdiction."""
    code = country_code.strip().upper()
    if code not in CORPORA:
        return []
    chunks = _vector_search(code, query, top_k)
    if chunks is None:
        return _keyword_search(code, query, top_k)
    return [c for c in chunks if c["similarity"] >= settings.RAG_MIN_SIMILARITY]


# --------------------------------------------------------------------------- generation
_SYSTEM_INSTRUCTION = (
    "You are the ARGUS regulatory research assistant. Answer ONLY from the numbered excerpts "
    "provided. Cite every factual statement with the excerpt number in square brackets, e.g. [1] "
    "or [1][3]. If the excerpts do not answer the question, say exactly which part is not covered "
    "and recommend the relevant authority. Never invent rates, thresholds, fees, deadlines or "
    "licence names. Keep the answer concise and structured."
)


def _generate_with_gemini(prompt: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """Returns (text, model_used, error)."""
    if not settings.GEMINI_API_KEY:
        return None, None, "GEMINI_API_KEY is not configured"
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return None, None, "google-genai is not installed"

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    last_error = None
    for model in [m for m in (settings.GEMINI_MODEL, settings.GEMINI_FALLBACK_MODEL) if m]:
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=_SYSTEM_INSTRUCTION,
                    temperature=0.1,
                    max_output_tokens=1200,
                ),
            )
            text = (response.text or "").strip() if response else ""
            if text:
                return text, model, None
            last_error = f"{model} returned an empty response"
        except Exception as exc:
            last_error = f"{model}: {type(exc).__name__}"
            logger.warning("Gemini call failed on %s: %s", model, exc)
    return None, None, last_error


def _validate_citations(answer: str, n_chunks: int) -> Tuple[List[int], List[int]]:
    cited = sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", answer)})
    valid = [n for n in cited if 1 <= n <= n_chunks]
    invalid = [n for n in cited if n not in valid]
    return valid, invalid


def synthesize_rag_answer(query: str, country_code: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    code = country_code.strip().upper()
    corpus = CORPORA.get(code)
    if corpus is None:
        return {
            "answer": f"No regulatory corpus is configured for {code}.",
            "mode": "unsupported",
            "notice": f"Supported jurisdictions: {', '.join(CORPORA)}.",
            "citations": [],
        }
    if not chunks:
        indexed = _get_collection(code) is not None or bool(corpus.source_files())
        notice = (
            "No passage scored above the relevance threshold, so no answer was generated."
            if indexed else
            f"No official documents for {corpus.country_name} have been indexed yet."
        )
        return {
            "answer": (
                f"The indexed {corpus.country_name} sources do not cover this question. "
                f"Consult the competent authority ({', '.join(corpus.authorities[:3])})."
            ),
            "mode": "no_answer",
            "notice": notice,
            "citations": [],
        }

    excerpts = "\n\n".join(
        f"[{i}] {c.get('document_title') or c['source']} — {c['section']}"
        f"{' (' + c['source_url'] + ')' if c.get('source_url') else ''}\n{c['text']}"
        for i, c in enumerate(chunks, start=1)
    )
    prompt = f"Jurisdiction: {corpus.country_name}\n\nExcerpts:\n{excerpts}\n\nQuestion: {query}"
    text, model_used, error = _generate_with_gemini(prompt)

    if text:
        valid, invalid = _validate_citations(text, len(chunks))
        notice = None
        if not valid:
            notice = "The generated answer contained no citations; verify it against the excerpts below."
        elif invalid:
            notice = f"The answer referenced excerpt numbers that do not exist ({invalid}); treat those statements as unverified."
        return {"answer": text, "mode": "retrieval_augmented", "notice": notice,
                "citations": valid, "model": model_used}

    # Extractive context mode: the passages themselves, clearly labelled.
    body = "\n\n".join(f"**[{i}] {c['section']}**\n\n{c['text']}" for i, c in enumerate(chunks[:2], start=1))
    return {
        "answer": body,
        "mode": "retrieval_only",
        "notice": f"AI synthesis unavailable ({error}). Showing the most relevant official passages verbatim.",
        "citations": list(range(1, min(2, len(chunks)) + 1)),
    }


def query_regulatory_assistant(query: str, country_code: str = "SG", top_k: int = TOP_K_DEFAULT) -> Dict[str, Any]:
    code = country_code.strip().upper()
    chunks = retrieve_regulatory_chunks(query=query, country_code=code, top_k=top_k)
    synthesis = synthesize_rag_answer(query=query, country_code=code, chunks=chunks)
    return {
        "query": query,
        "country_code": code,
        "answer": synthesis["answer"],
        "mode": synthesis["mode"],
        "chunks": chunks,
        "citations": synthesis.get("citations", []),
        "model": synthesis.get("model"),
        "similarity_threshold": settings.RAG_MIN_SIMILARITY,
        "disclaimer": LEGAL_DISCLAIMER,
        "supported_countries": supported_countries(),
        "notice": synthesis.get("notice"),
    }
