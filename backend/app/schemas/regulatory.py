"""Pydantic schemas for the ARGUS Regulatory RAG Knowledge Assistant."""

from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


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
        pattern=r"^[A-Za-z]{2}$",
        json_schema_extra={"example": "SG"},
    )
    top_k: int = Field(
        4,
        ge=1,
        le=10,
        description="Number of relevant document chunks to retrieve",
        json_schema_extra={"example": 4},
    )

    @field_validator("country_code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class RegulatoryChunk(BaseModel):
    source: str = Field(..., description="Source document file name")
    section: str = Field(..., description="Document section or regulatory topic")
    chunk_id: int = Field(..., description="Index of the chunk in the vector store")
    text: str = Field(..., description="Retrieved excerpt from official statutory guide")
    source_url: Optional[str] = Field(None, description="Official government citation URL")
    document_title: Optional[str] = Field(None, description="Title of the source document")
    authority: Optional[str] = Field(None, description="Issuing authority, when recorded")
    retrieved_at: Optional[str] = Field(None, description="Date the source text was retrieved")
    similarity: float = Field(..., description="Relevance score in [0,1]; see score_type")
    retrieval_method: str = Field("vector", description="'vector' or 'keyword' (fallback)")
    score_type: str = Field("cosine_similarity", description="'cosine_similarity' or 'keyword_coverage'")


class RegulatoryQueryResponse(BaseModel):
    query: str = Field(..., description="Original user question")
    country_code: str = Field(..., description="Target jurisdiction code")
    answer: str = Field(..., description="Grounded response or synthesized regulatory summary")
    mode: str = Field(
        ...,
        description="'retrieval_augmented' (LLM answer from excerpts), 'retrieval_only' (verbatim passages), "
                    "'no_answer' (nothing above threshold) or 'unsupported'",
    )
    citations: List[int] = Field(default_factory=list, description="1-based excerpt numbers cited by the answer")
    model: Optional[str] = Field(None, description="Generative model used, if any")
    similarity_threshold: Optional[float] = Field(None, description="Minimum relevance applied to vector results")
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


class RegulatoryCoverageItem(BaseModel):
    country_code: str
    country_name: str
    indexed_chunks: int
    source_documents: int
    authorities: List[str]
    available: bool
