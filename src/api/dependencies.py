from dataclasses import dataclass
from time import perf_counter
from typing import Annotated, Any

from fastapi import Depends, Request
from qdrant_client import QdrantClient

from src.config import Settings
from src.generation.llm_client import BaseLLMClient, build_client
from src.generation.pipeline import answer_from_hits
from src.ingestion.pipeline import IndexUnavailable, KnowledgeIndex
from src.logging_utils import elapsed, event
from src.retrieval.bm25 import BM25Index
from src.retrieval.dense import DenseIndex
from src.retrieval.pipeline import Retriever
from src.retrieval.reranker import Reranker
from src.schemas.query import QueryRequest, QueryResponse


@dataclass
class Services:
    settings: Settings
    index: KnowledgeIndex
    llm: BaseLLMClient

    def close(self):
        try:
            self.llm.close()
        finally:
            self.index.retriever.dense.client.close()

    def query(self, request: QueryRequest) -> QueryResponse:
        start = perf_counter()
        with self.index.lock:
            if not self.index.consistent:
                raise IndexUnavailable("Indexes are out of sync. Run ingestion.")
            limit = (
                request.top_k if "top_k" in request.model_fields_set else self.settings.top_k_final
            )
            try:
                hits, latency = self.index.retriever.retrieve(
                    request.query, request.retrieval_mode, limit
                )
            except Exception as exc:
                event("retrieval_failed", error=type(exc).__name__)
                raise IndexUnavailable("Retrieval is unavailable") from exc
        result = answer_from_hits(request, hits, latency, self.settings, self.llm)
        result.latency.total_ms = elapsed(start)
        event(
            "query",
            mode=request.retrieval_mode,
            reason=result.abstention_reason,
            citations=len(result.citations),
            latency=result.latency.model_dump(),
        )
        return result


def build_services(
    settings: Settings,
    *,
    encoder: Any = None,
    cross_encoder: Any = None,
    llm: BaseLLMClient | None = None,
) -> Services:
    if encoder is None or cross_encoder is None:
        import torch
        from sentence_transformers import CrossEncoder, SentenceTransformer

        torch.set_num_threads(settings.cpu_threads)
        encoder = SentenceTransformer(settings.embedding_model, device="cpu")
        cross_encoder = CrossEncoder(settings.reranker_model, device="cpu")
    client = (
        QdrantClient(":memory:")
        if settings.qdrant_url == ":memory:"
        else QdrantClient(url=settings.qdrant_url, timeout=10)
    )
    try:
        dense = DenseIndex(settings, encoder, client)
        bm25 = BM25Index.load(settings.bm25_index_path)
        index = KnowledgeIndex(Retriever(settings, dense, bm25, Reranker(cross_encoder)))
        return Services(settings, index, llm or build_client(settings))
    except Exception:
        client.close()
        raise


def services(request: Request) -> Services:
    return request.app.state.services


Service = Annotated[Services, Depends(services)]
