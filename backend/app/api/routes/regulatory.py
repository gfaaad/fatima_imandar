"""FastAPI routes for the ARGUS Regulatory RAG Knowledge Assistant.

Provides endpoint:
- POST /api/v1/regulatory/query: Semantic vector retrieval and grounded statutory answer synthesis.
"""

import logging
from fastapi import APIRouter, HTTPException, status
from app.schemas.regulatory import RegulatoryQueryRequest, RegulatoryQueryResponse
from app.services.rag_service import query_regulatory_assistant

logger = logging.getLogger("argus.api.regulatory")

router = APIRouter(prefix="/regulatory", tags=["Regulatory RAG"])


@router.post(
    "/query",
    response_model=RegulatoryQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Query Regulatory Knowledge Base",
    description="Performs semantic vector retrieval against official statutory guides and generates grounded answers.",
)
def query_regulatory(payload: RegulatoryQueryRequest) -> RegulatoryQueryResponse:
    """Answers regulatory expansion inquiries citing indexed statutory documents."""
    try:
        result = query_regulatory_assistant(
            query=payload.query,
            country_code=payload.country_code,
            top_k=payload.top_k,
        )
        return RegulatoryQueryResponse(**result)
    except Exception as exc:
        logger.error("Regulatory assistant inquiry failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while querying the regulatory knowledge base.",
        )
