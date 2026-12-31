from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM settings
    llm_provider: Literal["openai", "anthropic", "mock"] = "mock"
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4o-mini"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-4-5"

    # Storage & vector DB
    qdrant_url: str = ":memory:"
    qdrant_collection: str = "knowledge_chunks"
    corpus_dir: Path = Path("data/corpus")
    bm25_index_path: Path = Path("data/index_store/bm25_index.json")

    # Embedding & reranker models
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    cpu_threads: int = Field(default=2, ge=1, le=64)

    # Chunking
    chunk_size_tokens: int = Field(default=450, ge=100, le=2000)
    chunk_overlap_tokens: int = Field(default=70, ge=0, le=500)

    # Retrieval hyperparameters
    top_k_dense: int = Field(default=20, ge=1, le=100)
    top_k_bm25: int = Field(default=20, ge=1, le=100)
    top_k_fused: int = Field(default=20, ge=1, le=100)
    top_k_final: int = Field(default=5, ge=1, le=20)
    rrf_k: int = Field(default=60, ge=1)

    # Abstention & verification
    rerank_abstention_logit: float = -1.0
    strict_citation_mode: bool = True

    @model_validator(mode="after")
    def validate_window(self):
        if self.chunk_overlap_tokens >= self.chunk_size_tokens:
            raise ValueError("Chunk overlap must be smaller than the window")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
