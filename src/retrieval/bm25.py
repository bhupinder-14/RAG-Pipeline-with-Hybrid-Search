import json
import os
import re
import tempfile
from pathlib import Path

from rank_bm25 import BM25Okapi

from src.schemas.documents import Chunk, RetrievedChunk

STOP = {"the", "is", "at", "of", "a", "an"}
TECH = re.compile(r"[a-z0-9]+(?:[_.-][a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    terms = []
    for token in TECH.findall(text.lower()):
        if token not in STOP:
            terms.append(token)
        if "-" in token or "_" in token:
            terms.extend(part for part in re.split(r"[-_]", token) if part not in STOP)
    return terms


class BM25Index:
    def __init__(self, chunks: list[Chunk], tokens: list[list[str]] | None = None):
        self.chunks = chunks
        self.tokens = tokens if tokens is not None else [tokenize(c.text) for c in chunks]
        if len(self.tokens) != len(chunks):
            raise ValueError("Corrupt BM25 snapshot")
        self.index = BM25Okapi(self.tokens) if any(self.tokens) else None

    def search(self, query: str, limit: int) -> list[RetrievedChunk]:
        terms = tokenize(query)
        if not self.index or not terms:
            return []
        scores = self.index.get_scores(terms)
        # Filter by actual lexical match. Okapi can assign zero or negative IDF on tiny sets.
        indices = [i for i, doc in enumerate(self.index.doc_freqs) if any(t in doc for t in terms)]
        indices.sort(key=lambda i: (-scores[i], self.chunks[i].chunk_id))
        return [
            RetrievedChunk(chunk=self.chunks[i], bm25_rank=rank, bm25_score=float(scores[i]))
            for rank, i in enumerate(indices[:limit], 1)
        ]

    def save(self, path: Path):
        path.parent.mkdir(exist_ok=True, parents=True)
        data = {
            "version": 1,
            "tokens": self.tokens,
            "chunks": [c.model_dump() for c in self.chunks],
        }
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as f:
            tmp = Path(f.name)
            try:
                json.dump(data, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            except BaseException:
                f.close()
                tmp.unlink(missing_ok=True)
                raise
        try:
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)

    @classmethod
    def load(cls, path: Path) -> "BM25Index":
        if not path.exists():
            return cls([])
        data = json.loads(path.read_text(encoding="utf8"))
        if data["version"] != 1:
            raise ValueError("Incompatible BM25 snapshot")
        chunks = [Chunk.model_validate(c) for c in data["chunks"]]
        if data["tokens"] != [tokenize(c.text) for c in chunks]:
            raise ValueError("Snapshot tokens do not match chunks")
        return cls(chunks, data["tokens"])
