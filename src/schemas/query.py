from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RetrievalMode = Literal["dense", "bm25", "hybrid", "hybrid_rerank"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class QueryRequest(StrictModel):
    query: str = Field(..., min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    retrieval_mode: RetrievalMode = "hybrid_rerank"


class CitationItem(StrictModel):
    chunk_id: str = Field(
        ...,
        description="Exact chunk_id from provided context, e.g. 'redis-failover::c03'",
    )
    quote: str = Field(
        ...,
        min_length=5,
        description="Short verbatim excerpt copied from the cited chunk",
    )


class LLMGroundedOutput(StrictModel):
    sufficient_context: bool = Field(
        ...,
        description="True only if the provided chunks directly support answering the question.",
    )
    answer: str = Field(
        ...,
        description="Concise answer grounded strictly in context, citing sources inline like [chunk_id].",
    )
    citations: list[CitationItem]


class VerifiedCitation(BaseModel):
    chunk_id: str
    doc_id: str
    source_file: str
    section_title: str | None = None
    quote: str
    page_number: int | None = None
    reranker_score: float | None
    match_type: Literal["exact_substring", "normalized_substring", "token_overlap"]


class VerificationReport(BaseModel):
    passed: bool
    total_claimed_citations: int
    verified_citations_count: int
    dropped_invalid_chunk_ids: list[str] = Field(default_factory=list)
    dropped_ungrounded_quotes: list[str] = Field(default_factory=list)
    dropped_orphan_inline_markers: list[str] = Field(default_factory=list)
    uncited_sentences: int = 0
    fallback_triggered: bool = False


class LatencyBreakdown(BaseModel):
    dense_ms: float = 0.0
    bm25_ms: float = 0.0
    rrf_ms: float = 0.0
    rerank_ms: float = 0.0
    llm_ms: float = 0.0
    verify_ms: float = 0.0
    total_ms: float = 0.0


class QueryResponse(BaseModel):
    query: str
    retrieval_mode: RetrievalMode
    answer: str
    abstained: bool
    abstention_reason: str | None = None
    citations: list[VerifiedCitation] = Field(default_factory=list)
    verification: VerificationReport
    top_reranker_score: float | None = None
    latency: LatencyBreakdown
