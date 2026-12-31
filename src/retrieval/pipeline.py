from dataclasses import dataclass
from time import perf_counter

from src.config import Settings
from src.logging_utils import elapsed, stage
from src.retrieval.bm25 import BM25Index
from src.retrieval.dense import DenseIndex
from src.retrieval.fusion import reciprocal_rank_fusion
from src.retrieval.reranker import Reranker
from src.schemas.documents import RetrievedChunk
from src.schemas.query import LatencyBreakdown, RetrievalMode


@dataclass
class Retriever:
    settings: Settings
    dense: DenseIndex
    bm25: BM25Index
    reranker: Reranker

    def retrieve(
        self, query: str, mode: RetrievalMode = "hybrid_rerank", top_k: int | None = None
    ) -> tuple[list[RetrievedChunk], LatencyBreakdown]:
        t = perf_counter()
        cfg = self.settings
        limit = top_k or cfg.top_k_final
        latency = LatencyBreakdown()
        dense, lexical = [], []
        if mode != "bm25":
            with stage(latency, "dense_ms"):
                dense = self.dense.search(query, cfg.top_k_dense)
        if mode != "dense":
            with stage(latency, "bm25_ms"):
                lexical = self.bm25.search(query, cfg.top_k_bm25)
        if mode in ("hybrid", "hybrid_rerank"):
            with stage(latency, "rrf_ms"):
                hits = reciprocal_rank_fusion(dense, lexical, cfg.rrf_k, cfg.top_k_fused)
            if mode == "hybrid_rerank":
                with stage(latency, "rerank_ms"):
                    hits = self.reranker.rank(query, hits, limit)
        else:
            hits = dense if mode == "dense" else lexical
        latency.total_ms = elapsed(t)
        return hits[:limit], latency
