from collections import Counter
from threading import RLock
from time import perf_counter

from src.ingestion.chunker import chunk_document
from src.logging_utils import elapsed, event
from src.retrieval.bm25 import BM25Index
from src.retrieval.pipeline import Retriever
from src.schemas.documents import (
    DocumentListResponse,
    DocumentSummary,
    IngestResponse,
    ParsedDocument,
)


class IndexUnavailable(RuntimeError):
    pass


class KnowledgeIndex:
    """Serialize index reads and writes in one process. Fail closed after partial writes."""

    def __init__(self, retriever: Retriever):
        self.retriever = retriever
        self.lock = RLock()
        self.consistent = False
        if retriever.settings.qdrant_url == ":memory:":
            retriever.dense.replace(retriever.bm25.chunks)
        self.ready()

    def ready(self) -> bool:
        with self.lock:
            r = self.retriever
            try:
                self.consistent = (
                    r.dense.encoder is not None
                    and r.reranker.model is not None
                    and r.dense.synced(r.bm25.chunks)
                )
            except Exception as exc:
                self.consistent = False
                event("index_unavailable", error=type(exc).__name__)
            return self.consistent

    def ingest(self, docs: list[ParsedDocument], rebuild: bool = True) -> IngestResponse:
        start = perf_counter()
        r = self.retriever
        cfg = r.settings
        if not docs:
            raise ValueError("No supported documents in this directory")
        ids = {d.doc_id for d in docs}
        if len(ids) != len(docs):
            raise ValueError("Two document paths resolve to the same ID")
        new = [
            c
            for d in docs
            for c in chunk_document(d, cfg.chunk_size_tokens, cfg.chunk_overlap_tokens)
        ]
        if not new:
            raise ValueError("No extractable text in documents")
        with self.lock:
            if not rebuild:
                new.extend(c for c in r.bm25.chunks if c.doc_id not in ids)
            next_bm25 = BM25Index(sorted(new, key=lambda c: (c.doc_id, c.chunk_index)))
            self.consistent = False
            try:
                r.dense.replace(next_bm25.chunks)
                if not r.dense.synced(next_bm25.chunks):
                    raise IndexUnavailable("Unexpected vector snapshot")
                next_bm25.save(cfg.bm25_index_path)
            except Exception as exc:
                event("index_write_failed", error=type(exc).__name__)
                raise IndexUnavailable("Index write failed. Retry ingestion.") from exc
            r.bm25 = next_bm25
            self.consistent = True
        return IngestResponse(
            documents_processed=len(docs), chunks_indexed=len(new), duration_ms=elapsed(start)
        )

    def documents(self) -> DocumentListResponse:
        with self.lock:
            chunks = self.retriever.bm25.chunks
            counts = Counter((c.doc_id, c.source_file) for c in chunks)
            docs = [
                DocumentSummary(doc_id=key, source_file=file, chunk_count=n)
                for (key, file), n in sorted(counts.items())
            ]
            return DocumentListResponse(
                total_documents=len(docs), total_chunks=len(chunks), documents=docs
            )
