from abc import ABC, abstractmethod
from typing import Literal

from src.config import Settings
from src.generation.prompts import SYSTEM, user_prompt
from src.retrieval.bm25 import tokenize
from src.schemas.documents import RetrievedChunk
from src.schemas.query import CitationItem, LLMGroundedOutput


class BaseLLMClient(ABC):
    @abstractmethod
    def generate(self, query: str, chunks: list[RetrievedChunk]) -> LLMGroundedOutput: ...

    def close(self) -> None:
        return None


class OpenAIClient(BaseLLMClient):
    def __init__(self, settings: Settings):
        from openai import OpenAI

        if not settings.openai_api_key or not settings.openai_api_key.get_secret_value():
            raise ValueError("Set OPENAI_API_KEY or select LLM_PROVIDER=mock")
        self.client = OpenAI(
            api_key=settings.openai_api_key.get_secret_value(), timeout=40, max_retries=1
        )
        self.model = settings.openai_model

    def generate(self, query: str, chunks: list[RetrievedChunk]) -> LLMGroundedOutput:
        response = self.client.chat.completions.parse(
            model=self.model,
            temperature=0.0,
            response_format=LLMGroundedOutput,
            messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": user_prompt(query, chunks)},
            ],
        )
        result = response.choices[0].message.parsed
        if result is None:
            return insufficient()
        return result

    def close(self):
        self.client.close()


class AnthropicClient(BaseLLMClient):
    def __init__(self, settings: Settings):
        from anthropic import Anthropic

        if not settings.anthropic_api_key or not settings.anthropic_api_key.get_secret_value():
            raise ValueError("Set ANTHROPIC_API_KEY or select LLM_PROVIDER=mock")
        self.client = Anthropic(
            api_key=settings.anthropic_api_key.get_secret_value(), timeout=40, max_retries=1
        )
        self.model = settings.anthropic_model

    def generate(self, query: str, chunks: list[RetrievedChunk]) -> LLMGroundedOutput:
        name = "submit_grounded_answer"
        response = self.client.messages.create(
            model=self.model,
            system=SYSTEM,
            max_tokens=1600,
            temperature=0.0,
            messages=[{"role": "user", "content": user_prompt(query, chunks)}],
            tools=[
                {
                    "name": name,
                    "description": "Submit a grounded answer with evidence.",
                    "input_schema": LLMGroundedOutput.model_json_schema(),
                }
            ],
            tool_choice={"type": "tool", "name": name},
        )
        for block in response.content:
            if block.type == "tool_use" and block.name == name:
                return LLMGroundedOutput.model_validate(block.input)
        return insufficient()

    def close(self):
        self.client.close()


def insufficient() -> LLMGroundedOutput:
    return LLMGroundedOutput(sufficient_context=False, answer="", citations=[])


class MockLLMClient(BaseLLMClient):
    """Extractive demo and fault-injection fixture. No remote generation."""

    def __init__(
        self, behavior: Literal["valid", "invalid_chunk", "fabricated_quote", "abstain"] = "valid"
    ):
        self.behavior = behavior
        self.call_count = 0

    def generate(self, query: str, chunks: list[RetrievedChunk]) -> LLMGroundedOutput:
        self.call_count += 1
        if self.behavior == "abstain" or not chunks:
            return insufficient()
        chunk = chunks[0].chunk
        body = chunk.text.partition("\n")[2] if chunk.text.startswith("[Doc:") else chunk.text
        terms = set(tokenize(query))
        lines = [s.strip() for s in body.splitlines() if len(s.strip()) >= 5]
        if not lines:
            return insufficient()
        line = max(lines, key=lambda s: len(set(tokenize(s)) & terms))
        key = "invented::c99" if self.behavior == "invalid_chunk" else chunk.chunk_id
        quote = (
            "A fabricated feature never documented anywhere."
            if self.behavior == "fabricated_quote"
            else line
        )
        # A single source line can contain multiple commands or sentences.
        import re

        parts = re.split(r"(?<=[.!?])\s+", line)
        answer = " ".join(f"{part.rstrip('.!?')} [{key}]." for part in parts)
        return LLMGroundedOutput(
            sufficient_context=True,
            answer=answer,
            citations=[CitationItem(chunk_id=key, quote=quote)],
        )


def build_client(settings: Settings) -> BaseLLMClient:
    if settings.llm_provider == "openai":
        return OpenAIClient(settings)
    if settings.llm_provider == "anthropic":
        return AnthropicClient(settings)
    return MockLLMClient()
