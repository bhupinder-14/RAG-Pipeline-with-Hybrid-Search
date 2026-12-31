import pytest

from src.generation.abstention import FALLBACK
from src.generation.llm_client import MockLLMClient
from src.generation.verifier import match_quote, verify
from src.ingestion.chunker import chunk_document
from src.ingestion.loader import parse_bytes
from src.schemas.documents import RetrievedChunk
from src.schemas.query import LLMGroundedOutput


@pytest.fixture
def hits():
    chunk = chunk_document(parse_bytes("x.md", b"Keep the circuit open for 15 seconds."))[0]
    return [RetrievedChunk(chunk=chunk, reranker_logit=4)]


def test_verified_and_orphan(hits):
    output = MockLLMClient().generate("When?", hits)
    output.answer = "Wait for 15 seconds [fake_chunk] [x::c01]."
    result = verify(output, hits)
    assert result.report.passed and result.citations[0].match_type == "exact_substring"
    assert result.report.dropped_orphan_inline_markers == ["fake_chunk"]
    assert "[fake_chunk]" not in result.answer


@pytest.mark.parametrize(
    "behavior,field",
    [
        ("invalid_chunk", "dropped_invalid_chunk_ids"),
        ("fabricated_quote", "dropped_ungrounded_quotes"),
        ("abstain", None),
    ],
)
def test_fallback(behavior, field, hits):
    output = MockLLMClient(behavior).generate("When?", hits)
    result = verify(output, hits)
    assert result.answer == FALLBACK and result.citations == []
    assert result.report.fallback_triggered and not result.report.passed
    if field:
        assert getattr(result.report, field)
    else:
        assert result.reason == "llm_insufficient_context"


def test_mixed_sentences(hits):
    out = MockLLMClient().generate("When?", hits)
    out.answer += " Another claim [orphan]."
    assert verify(out, hits).reason == "citation_verification_failed"
    assert verify(out, hits, strict_mode=False).report.passed
    out.answer = "[x::c01]"
    assert not verify(out, hits).report.passed


def test_matching():
    assert match_quote("wait now", "**Wait**   now") == "normalized_substring"
    assert (
        match_quote("rotate all keys once every month", "Rotate all keys ... every month")
        == "token_overlap"
    )
    assert not match_quote("*****", "This is evidence")
    assert not match_quote(
        "Keep the circuit open for 51 seconds", "Keep the circuit open for 15 seconds"
    )
    assert not match_quote("You may not skip fencing here", "You may skip fencing here")
    assert not match_quote("cache cache cache cache cache", "cache is ready")


def test_strict_schema():
    with pytest.raises(ValueError):
        LLMGroundedOutput.model_validate(
            dict(answer="wrong", sufficient_context="true", citations=[], mystery=1)
        )
