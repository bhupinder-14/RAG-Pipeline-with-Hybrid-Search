from time import perf_counter

from src.config import Settings
from src.generation.abstention import FALLBACK, low_confidence
from src.generation.llm_client import BaseLLMClient
from src.generation.verifier import verify
from src.logging_utils import elapsed, stage
from src.schemas.documents import RetrievedChunk
from src.schemas.query import LatencyBreakdown, QueryRequest, QueryResponse, VerificationReport


class GenerationUnavailable(RuntimeError):
    pass


def answer_from_hits(
    request: QueryRequest,
    hits: list[RetrievedChunk],
    latency: LatencyBreakdown,
    settings: Settings,
    llm: BaseLLMClient,
) -> QueryResponse:
    start = perf_counter()
    answer, citations, reason = FALLBACK, [], None
    report = VerificationReport(passed=False, total_claimed_citations=0, verified_citations_count=0)
    if low_confidence(
        hits, settings.rerank_abstention_logit, reranked=request.retrieval_mode == "hybrid_rerank"
    ):
        reason = "low_retrieval_confidence"
    else:
        try:
            with stage(latency, "llm_ms"):
                output = llm.generate(request.query, hits)
        except Exception as exc:
            raise GenerationUnavailable(
                "The provider did not return valid structured output"
            ) from exc
        with stage(latency, "verify_ms"):
            result = verify(output, hits, settings.strict_citation_mode)
            answer, citations, report, reason = (
                result.answer,
                result.citations,
                result.report,
                result.reason,
            )
    latency.total_ms += elapsed(start)
    return QueryResponse(
        query=request.query,
        retrieval_mode=request.retrieval_mode,
        answer=answer,
        abstained=reason is not None,
        abstention_reason=reason,
        citations=citations,
        top_reranker_score=hits[0].reranker_logit if hits else None,
        verification=report,
        latency=latency,
    )
