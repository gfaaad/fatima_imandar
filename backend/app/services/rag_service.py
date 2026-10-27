"""ARGUS AI Business Expansion Advisor - Regulatory RAG Service.

Provides vector similarity retrieval across curated statutory guides and
grounded answer synthesis (via Gemini or contextual extractive fallback).
"""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("argus.services.rag")

# Paths relative to backend
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ROOT_DIR = BACKEND_DIR.parent
RAG_DIR = ROOT_DIR / "RAG"
DOCUMENTS_DIR = RAG_DIR / "documents"
CHROMA_FOLDER = RAG_DIR / "chroma_db"
SINGAPORE_GUIDE_FILE = DOCUMENTS_DIR / "Singapore_Regulatory_Guide.txt"

COLLECTION_NAME = "singapore_regulations"
EMBEDDING_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
TOP_K_DEFAULT = 4

LEGAL_DISCLAIMER = (
    "ARGUS regulatory intelligence is provided for informational and planning purposes only "
    "and does not constitute formal legal, corporate tax, or immigration counsel. Always verify "
    "important expansion decisions with official government authorities (e.g., ACRA, IRAS, MOM, PDPC in Singapore) "
    "or licensed professional legal counsel."
)

# Global lazy-loaded resources
_chroma_client = None
_chroma_collection = None
_embedding_model = None


def _get_embedding_model():
    """Lazily load the sentence-transformers embedding model."""
    global _embedding_model
    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
            logger.info("SentenceTransformer model '%s' loaded successfully.", EMBEDDING_MODEL_NAME)
        except Exception as exc:
            logger.warning("Could not load local SentenceTransformer: %s", exc)
            _embedding_model = None
    return _embedding_model


def _get_chroma_collection():
    """Lazily load ChromaDB collection."""
    global _chroma_client, _chroma_collection
    if _chroma_collection is None and CHROMA_FOLDER.exists():
        try:
            import chromadb
            _chroma_client = chromadb.PersistentClient(path=str(CHROMA_FOLDER))
            _chroma_collection = _chroma_client.get_collection(COLLECTION_NAME)
            logger.info("ChromaDB collection '%s' loaded successfully (%d chunks).",
                        COLLECTION_NAME, _chroma_collection.count())
        except Exception as exc:
            logger.warning("Could not load ChromaDB collection: %s", exc)
            _chroma_collection = None
    return _chroma_collection


def _fallback_keyword_search(query: str, top_k: int = TOP_K_DEFAULT) -> List[Dict[str, Any]]:
    """Fallback text search in Singapore_Regulatory_Guide.txt if vector DB is unavailable."""
    if not SINGAPORE_GUIDE_FILE.exists():
        return []

    try:
        content = SINGAPORE_GUIDE_FILE.read_text(encoding="utf-8")
        # Split by sections (e.g., [4. WAYS TO SET UP...])
        raw_sections = re.split(r"\n(?=\[\d+\. )", content)
        query_words = set(re.findall(r"\w+", query.lower()))

        scored_sections = []
        for idx, sec in enumerate(raw_sections):
            sec_lower = sec.lower()
            header_match = re.search(r"\[(.*?)\]", sec)
            section_title = header_match.group(1) if header_match else f"Section {idx}"

            # Extract URL if present
            url_match = re.search(r"https?://[^\s\)]+", sec)
            source_url = url_match.group(0) if url_match else "https://www.acra.gov.sg"

            matches = sum(1 for w in query_words if w in sec_lower)
            if matches > 0:
                score = min(0.95, 0.4 + (matches * 0.1))
                scored_sections.append({
                    "source": "Singapore_Regulatory_Guide.txt",
                    "section": section_title,
                    "chunk_id": idx,
                    "text": sec.strip(),
                    "source_url": source_url,
                    "similarity": round(score, 4),
                })

        scored_sections.sort(key=lambda x: x["similarity"], reverse=True)
        return scored_sections[:top_k]
    except Exception as exc:
        logger.error("Error in fallback keyword search: %s", exc)
        return []


def retrieve_regulatory_chunks(query: str, country_code: str = "SG", top_k: int = TOP_K_DEFAULT) -> List[Dict[str, Any]]:
    """Retrieves top-k relevant regulatory passages using ChromaDB or fallback search."""
    clean_country = country_code.strip().upper()
    if clean_country != "SG":
        return []

    collection = _get_chroma_collection()
    model = _get_embedding_model()

    if collection is not None and model is not None:
        try:
            query_embedding = model.encode([query]).tolist()
            results = collection.query(
                query_embeddings=query_embedding,
                n_results=top_k,
                include=["documents", "metadatas", "distances"],
            )

            chunks = []
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]

            for doc, meta, dist in zip(docs, metas, distances):
                # Convert cosine distance to approximate similarity
                similarity = max(0.0, min(1.0, 1.0 - (dist / 2.0)))
                chunks.append({
                    "source": meta.get("source", "Singapore_Regulatory_Guide.txt"),
                    "section": meta.get("section", "General Singapore Regulations"),
                    "chunk_id": int(meta.get("chunk_id", 0)),
                    "text": doc.strip(),
                    "source_url": meta.get("source_url", "https://www.acra.gov.sg"),
                    "similarity": round(similarity, 4),
                })
            return chunks
        except Exception as exc:
            logger.warning("ChromaDB vector query failed, using textual fallback: %s", exc)

    return _fallback_keyword_search(query, top_k=top_k)


def synthesize_rag_answer(
    query: str,
    country_code: str,
    chunks: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Generates a grounded answer using Gemini LLM if available, or formats Context Mode."""
    clean_country = country_code.strip().upper()

    # Handle currently unsupported countries
    if clean_country != "SG":
        return {
            "answer": (
                f"Statutory RAG document indexing is currently specialized for Singapore (SG). "
                f"Curated guides for {clean_country} (UAE / Germany) are currently under development. "
                f"For {clean_country}, please refer to the ARGUS Side-by-Side Country Comparison, "
                f"World Bank Economic Profiles, and statutory tax benchmarks on the dashboard."
            ),
            "mode": "retrieval_only",
            "notice": f"Primary statutory knowledge base for {clean_country} is not yet indexed in RAG collection.",
        }

    if not chunks:
        return {
            "answer": (
                f"I could not locate specific statutory provisions matching your query in the Singapore "
                f"Regulatory Guide. Please consult the official ACRA (acra.gov.sg) or MOM (mom.gov.sg) portals."
            ),
            "mode": "retrieval_only",
            "notice": "No relevant document passages were retrieved above the similarity threshold.",
        }

    # Check for Gemini API key
    gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if gemini_key:
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)

            context_str = "\n\n---\n\n".join(
                f"[Source: {c['source']} | Section: {c['section']}]\n{c['text']}"
                for c in chunks
            )

            prompt = (
                f"You are the ARGUS Regulatory AI Advisor. Answer the following user question strictly and only "
                f"using the provided Singapore regulatory excerpts. Do not fabricate rules, visas, or fees.\n\n"
                f"Context Excerpts:\n{context_str}\n\n"
                f"Question: {query}\n\n"
                f"Provide a clear, grounded answer with citations to the sections mentioned in the excerpts."
            )

            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
            )
            if response and response.text:
                return {
                    "answer": response.text.strip(),
                    "mode": "retrieval_augmented",
                    "notice": None,
                }
        except Exception as exc:
            logger.warning("Gemini generation call failed, falling back to Context Mode: %s", exc)

    # Context Mode (Retrieval-Only Grounded Summary)
    primary = chunks[0]
    formatted_answer = (
        f"**Official Singapore Regulatory Guidance** (citing *{primary['section']}*):\n\n"
        f"{primary['text']}\n\n"
    )
    if len(chunks) > 1:
        formatted_answer += (
            f"**Additional statutory reference** (*{chunks[1]['section']}*):\n\n"
            f"{chunks[1]['text']}"
        )

    return {
        "answer": formatted_answer,
        "mode": "retrieval_only",
        "notice": "Generated via local extractive context mode (high-confidence retrieved statutory chunks).",
    }


def query_regulatory_assistant(query: str, country_code: str = "SG", top_k: int = TOP_K_DEFAULT) -> Dict[str, Any]:
    """Top-level entry point for regulatory queries."""
    clean_country = country_code.strip().upper()
    chunks = retrieve_regulatory_chunks(query=query, country_code=clean_country, top_k=top_k)
    synthesis = synthesize_rag_answer(query=query, country_code=clean_country, chunks=chunks)

    return {
        "query": query,
        "country_code": clean_country,
        "answer": synthesis["answer"],
        "mode": synthesis["mode"],
        "chunks": chunks,
        "disclaimer": LEGAL_DISCLAIMER,
        "supported_countries": ["SG"],
        "notice": synthesis.get("notice"),
    }
