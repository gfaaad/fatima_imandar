"""Pydantic schemas for the ARGUS Regulatory RAG Knowledge Assistant."""

from typing import List, Optional
from pydantic import BaseModel, Field


class RegulatoryQueryRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        max_length=500,
        description="User question regarding country regulatory, legal, tax, or visa requirements",
        json_schema_extra={"example": "What is Singapore's corporate tax rate?"},
    )
    country_code: str = Field(
        "SG",
        description="Target jurisdiction ISO-2 code ('SG', 'AE', 'DE')",
        json_schema_extra={"example": "SG"},
    )
    top_k: int = Field(
        4,
        ge=1,
        le=10,
        description="Number of relevant document chunks to retrieve",
        json_schema_extra={"example": 4},
    )


class RegulatoryChunk(BaseModel):
    source: str = Field(..., description="Source document file name")
    section: str = Field(..., description="Document section or regulatory topic")
    chunk_id: int = Field(..., description="Index of the chunk in the vector store")
    text: str = Field(..., description="Retrieved excerpt from official statutory guide")
    source_url: Optional[str] = Field(None, description="Official government citation URL")
    similarity: float = Field(..., description="Cosine similarity score (0.0 to 1.0)")


class RegulatoryQueryResponse(BaseModel):
    query: str = Field(..., description="Original user question")
    country_code: str = Field(..., description="Target jurisdiction code")
    answer: str = Field(..., description="Grounded response or synthesized regulatory summary")
    mode: str = Field(
        ...,
        description="Execution mode: 'retrieval_augmented' (LLM generation) or 'retrieval_only' (Context Mode)",
    )
    chunks: List[RegulatoryChunk] = Field(
        default_factory=list,
        description="Top retrieved official regulatory chunks with source attribution",
    )
    disclaimer: str = Field(
        ...,
        description="Mandatory legal, corporate tax, and immigration informational disclaimer",
    )
    supported_countries: List[str] = Field(
        default_factory=lambda: ["SG"],
        description="Jurisdictions with indexed primary statutory guides",
    )
    notice: Optional[str] = Field(
        None,
        description="Coverage notice or limitation advisory for currently unsupported jurisdictions",
    )
