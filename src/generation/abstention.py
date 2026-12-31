from src.schemas.documents import RetrievedChunk

FALLBACK = "Insufficient context in the indexed documents to answer this question."


def low_confidence(hits: list[RetrievedChunk], threshold: float, *, reranked: bool) -> bool:
    if not hits:
        return True
    if not reranked:
        return False
    scores = [h.reranker_logit for h in hits if h.reranker_logit is not None]
    return not scores or max(scores) < threshold
