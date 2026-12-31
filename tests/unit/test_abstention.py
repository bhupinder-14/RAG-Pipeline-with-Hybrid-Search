import pytest

from src.config import Settings
from src.generation.llm_client import MockLLMClient
from src.generation.pipeline import answer_from_hits
from src.ingestion.chunker import chunk_document
from src.ingestion.loader import parse_bytes
from src.schemas.documents import RetrievedChunk
from src.schemas.query import LatencyBreakdown, QueryRequest


@pytest.mark.parametrize("score,calls", [(-3, 0), (-1, 1), (0, 1), (None, 0)])
def test_gate(score, calls):
    hit = RetrievedChunk(
        chunk=chunk_document(parse_bytes("test.txt", b"Try again tomorrow."))[0],
        reranker_logit=score,
    )
    client = MockLLMClient()
    result = answer_from_hits(
        QueryRequest(query="When?"),
        [hit],
        LatencyBreakdown(),
        Settings(_env_file=None, rerank_abstention_logit=-1),
        client,
    )
    assert client.call_count == calls
    assert result.abstained == (calls == 0)
    if not calls:
        assert result.abstention_reason == "low_retrieval_confidence"
        assert not result.citations
