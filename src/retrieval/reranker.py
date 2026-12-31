import math
from typing import Any

from src.schemas.documents import RetrievedChunk


def sigmoid(logit: float) -> float:
    term = math.exp(-abs(logit))
    return (1 if logit >= 0 else term) / (1 + term)


class Reranker:
    def __init__(self, model: Any):
        self.model = model

    def rank(self, query: str, hits: list[RetrievedChunk], limit: int) -> list[RetrievedChunk]:
        if not hits:
            return []
        pairs = [(query, hit.chunk.text) for hit in hits]
        # Explicit identity prevents Sentence Transformers from applying its default sigmoid.
        logits = self.model.predict(
            pairs,
            activation_fn=lambda scores: scores,
            batch_size=len(pairs),
            show_progress_bar=False,
        )
        ranked = []
        for hit, score in zip(hits, logits, strict=True):
            raw = float(score)
            if not math.isfinite(raw):
                raise ValueError("Invalid reranker score")
            ranked.append(
                hit.model_copy(update={"reranker_logit": raw, "reranker_prob": sigmoid(raw)})
            )
        return sorted(ranked, key=lambda h: (-(h.reranker_logit or 0), h.chunk.chunk_id))[:limit]
