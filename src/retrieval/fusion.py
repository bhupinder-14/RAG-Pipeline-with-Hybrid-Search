from src.schemas.documents import RetrievedChunk


def reciprocal_rank_fusion(
    dense: list[RetrievedChunk], bm25: list[RetrievedChunk], k: int = 60, limit: int = 20
) -> list[RetrievedChunk]:
    merged: dict[str, RetrievedChunk] = {}
    for source, hits in (("dense", dense), ("bm25", bm25)):
        seen: set[str] = set()
        for rank, hit in enumerate(hits, 1):
            key = hit.chunk.chunk_id
            if key in seen:
                continue
            seen.add(key)
            if key not in merged:
                merged[key] = RetrievedChunk(chunk=hit.chunk)
            item = merged[key]
            setattr(item, f"{source}_rank", rank)
            setattr(item, f"{source}_score", getattr(hit, f"{source}_score"))
            item.rrf_score = (item.rrf_score or 0.0) + 1 / (k + rank)
    return sorted(merged.values(), key=lambda c: (-(c.rrf_score or 0), c.chunk.chunk_id))[:limit]
