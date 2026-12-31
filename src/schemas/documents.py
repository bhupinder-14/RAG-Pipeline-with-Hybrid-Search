from pydantic import BaseModel, ConfigDict, Field


class ParsedSection(BaseModel):
    """Logical section extracted from a document prior to chunking."""

    heading: str | None = None
    text: str
    page_number: int | None = None


class ParsedDocument(BaseModel):
    doc_id: str
    title: str
    source_file: str
    file_type: str
    sections: list[ParsedSection]


class Chunk(BaseModel):
    chunk_id: str = Field(..., description="Deterministic ID, e.g. 'redis-failover::c03'")
    point_id: str = Field(..., description="UUIDv5 derived from chunk_id for Qdrant")
    doc_id: str
    title: str
    source_file: str
    section_title: str | None = None
    page_number: int | None = None
    chunk_index: int
    text: str = Field(..., description="Contextualized text indexed by Qdrant and BM25")
    token_count: int = 0


class RetrievedChunk(BaseModel):
    """Chunk enriched with per-stage retrieval and reranking provenance."""

    chunk: Chunk
    dense_score: float | None = None
    dense_rank: int | None = None
    bm25_score: float | None = None
    bm25_rank: int | None = None
    rrf_score: float | None = None
    reranker_logit: float | None = None
    reranker_prob: float | None = None


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    corpus_dir: str | None = None
    rebuild: bool = True


class IngestResponse(BaseModel):
    documents_processed: int
    chunks_indexed: int
    duration_ms: float


class DocumentSummary(BaseModel):
    doc_id: str
    source_file: str
    chunk_count: int


class DocumentListResponse(BaseModel):
    total_documents: int
    total_chunks: int
    documents: list[DocumentSummary]
