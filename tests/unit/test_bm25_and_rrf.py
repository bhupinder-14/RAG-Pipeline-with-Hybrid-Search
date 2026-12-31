import numpy as np
import pytest

from src.ingestion.chunker import chunk_document
from src.ingestion.loader import parse_bytes
from src.retrieval.bm25 import BM25Index, tokenize
from src.retrieval.fusion import reciprocal_rank_fusion
from src.retrieval.reranker import Reranker
from src.schemas.documents import RetrievedChunk


def make_hits():
    return [
        RetrievedChunk(chunk=chunk_document(parse_bytes(f"{s}.md", body))[0])
        for s, body in zip(
            "abcd", [b"ERR_AUTH_4092", b"Gateway v2.4", b"Backups", b"Queue lag"], strict=True
        )
    ]


def test_technical_tokens():
    assert tokenize("The ERR_AUTH_4092 at v2.4") == ["err_auth_4092", "err", "auth", "4092", "v2.4"]
    assert tokenize("x-idempotency-key") == ["x-idempotency-key", "x", "idempotency", "key"]


def test_persistence(tmp_path):
    idx = BM25Index([h.chunk for h in make_hits()])
    idx.save(tmp_path / "idx.json")
    loaded = BM25Index.load(tmp_path / "idx.json")
    assert idx.search("auth", 5) == loaded.search("auth", 5)
    assert loaded.search("ERR_AUTH_4092", 1)[0].chunk.doc_id == "a"
    assert not loaded.search("xyz", 5)


def test_rrf_ranks():
    a, b, c, d = make_hits()
    result = reciprocal_rank_fusion([a, b], [c, d, a])
    assert result[0].rrf_score == pytest.approx(1 / 61 + 1 / 63)
    assert (result[0].dense_rank, result[0].bm25_rank) == (1, 3)
    assert result[2].rrf_score == 1 / 62
    assert [h.chunk.doc_id for h in result] == ["a", "c", "b", "d"]
    assert a.rrf_score is None


def test_activation_and_batch():
    class Model:
        def predict(self, pairs, activation_fn, **kwargs):
            assert len(pairs) == 4
            return activation_fn(np.array([-1000, 3, -2, 0]))

    result = Reranker(Model()).rank("why", make_hits(), 4)
    assert [h.reranker_logit for h in result] == [3, 0, -2, -1000]
    assert result[1].reranker_prob == 0.5 and result[-1].reranker_prob == 0
