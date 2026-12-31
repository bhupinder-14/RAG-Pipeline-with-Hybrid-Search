from typing import Any

from qdrant_client import QdrantClient, models

from src.config import Settings
from src.schemas.documents import Chunk, RetrievedChunk

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class DenseIndex:
    def __init__(self, settings: Settings, encoder: Any, client: QdrantClient):
        self.encoder = encoder
        self.client = client
        self.collection = settings.qdrant_collection
        self.model = settings.embedding_model
        self.size = (
            encoder.get_embedding_dimension()
            if hasattr(encoder, "get_embedding_dimension")
            else encoder.get_sentence_embedding_dimension()
        )
        if not client.collection_exists(self.collection):
            client.create_collection(
                self.collection,
                vectors_config=models.VectorParams(size=self.size, distance=models.Distance.COSINE),
            )
        config = client.get_collection(self.collection).config.params.vectors
        if (
            not isinstance(config, models.VectorParams)
            or config.size != self.size
            or config.distance != models.Distance.COSINE
        ):
            raise ValueError(
                "Choose a dedicated cosine collection matching the embedding dimension"
            )

    def payload(self, chunk: Chunk) -> dict:
        return {**chunk.model_dump(), "_embedding_model": self.model}

    def snapshot(self) -> dict[str, Any]:
        """Small single-node corpus. Check all payloads to catch equal-count drift."""
        offset = None
        rows = {}
        while True:
            page, offset = self.client.scroll(
                self.collection, offset=offset, limit=256, with_payload=True, with_vectors=False
            )
            rows.update({str(row.id): row.payload for row in page})
            if offset is None:
                return rows

    def synced(self, chunks: list[Chunk]) -> bool:
        return self.snapshot() == {c.point_id: self.payload(c) for c in chunks}

    def replace(self, chunks: list[Chunk]):
        current = self.snapshot()
        changed = [c for c in chunks if current.get(c.point_id) != self.payload(c)]
        for i in range(0, len(changed), 64):
            batch = changed[i : i + 64]
            vectors = self.encoder.encode(
                [c.text for c in batch],
                normalize_embeddings=True,
                show_progress_bar=False,
                batch_size=16,
            )
            points = [
                models.PointStruct(id=c.point_id, vector=v.tolist(), payload=self.payload(c))
                for c, v in zip(batch, vectors, strict=True)
            ]
            self.client.upsert(self.collection, points=points, wait=True)
        stale = set(current) - {c.point_id for c in chunks}
        if stale:
            self.client.delete(
                self.collection,
                points_selector=models.PointIdsList(points=sorted(stale)),
                wait=True,
            )

    def search(self, query: str, limit: int) -> list[RetrievedChunk]:
        vector = self.encoder.encode(
            [QUERY_PREFIX + query], normalize_embeddings=True, show_progress_bar=False
        )[0]
        points = self.client.query_points(
            self.collection, query=vector.tolist(), limit=limit, with_payload=True
        ).points
        hits = [(Chunk.model_validate(p.payload), p.score) for p in points]
        hits.sort(key=lambda v: (-v[1], v[0].chunk_id))
        return [
            RetrievedChunk(chunk=chunk, dense_rank=rank, dense_score=score)
            for rank, (chunk, score) in enumerate(hits, 1)
        ]
