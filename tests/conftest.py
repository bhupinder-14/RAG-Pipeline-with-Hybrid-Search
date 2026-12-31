import hashlib
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import build_services
from src.api.main import create_app
from src.config import Settings
from src.generation.llm_client import MockLLMClient
from src.retrieval.bm25 import tokenize


class TestEncoderStub:
    def get_embedding_dimension(self):
        return 384

    def encode(self, texts, normalize_embeddings, **kwargs):
        assert normalize_embeddings
        vectors = np.zeros((len(texts), 384), dtype=np.float32)
        for row, text in zip(vectors, texts, strict=True):
            for term in tokenize(text):
                row[int.from_bytes(hashlib.sha256(term.encode()).digest()[:2], "big") % 384] += 1
            row /= max(1.0, float(np.linalg.norm(row)))
        return vectors


class TestCrossEncoderStub:
    def predict(self, pairs, activation_fn, **kwargs):
        scores = [2 * len(set(tokenize(q)) & set(tokenize(t))) - 2 for q, t in pairs]
        return activation_fn(np.asarray(scores))


def offline(settings):
    return build_services(
        settings,
        encoder=TestEncoderStub(),
        cross_encoder=TestCrossEncoderStub(),
        llm=MockLLMClient(),
    )


@pytest.fixture
def config(tmp_path):
    return Settings(
        _env_file=None,
        corpus_dir=Path("data/corpus"),
        qdrant_url=":memory:",
        bm25_index_path=tmp_path / "bm25.json",
        llm_provider="mock",
        rerank_abstention_logit=-1,
        strict_citation_mode=True,
    )


@pytest.fixture
def client(config):
    with TestClient(create_app(config, offline)) as http:
        yield http
