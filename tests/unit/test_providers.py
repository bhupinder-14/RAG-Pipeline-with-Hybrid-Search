"""Exercise provider SDK serialization and validation with a local HTTP transport."""

import json

import httpx

from src.config import Settings
from src.generation.llm_client import AnthropicClient, OpenAIClient

GROUND = {"answer": "I need more context.", "sufficient_context": False, "citations": []}


def test_openai_schema(monkeypatch):
    import openai

    def respond(request):
        payload = json.loads(request.content)
        schema = payload["response_format"]["json_schema"]
        assert schema["strict"] is True
        assert sorted(schema["schema"]["required"]) == sorted(GROUND)
        return httpx.Response(
            200,
            json={
                "id": "test",
                "created": 0,
                "model": "test",
                "object": "chat.completion",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": json.dumps(GROUND)},
                    }
                ],
            },
        )

    real = openai.OpenAI
    http = httpx.Client(transport=httpx.MockTransport(respond), trust_env=False)
    monkeypatch.setattr(openai, "OpenAI", lambda **kw: real(http_client=http, **kw))
    provider = OpenAIClient(Settings(_env_file=None, openai_api_key="test"))
    assert provider.generate("test", []).model_dump() == GROUND
    provider.close()


def test_anthropic_tool(monkeypatch):
    import anthropic

    def respond(request):
        payload = json.loads(request.content)
        name = payload["tools"][0]["name"]
        assert payload["tool_choice"] == {"type": "tool", "name": name}
        return httpx.Response(
            200,
            json={
                "id": "test",
                "role": "assistant",
                "type": "message",
                "model": "test",
                "usage": {"input_tokens": 1, "output_tokens": 1},
                "stop_reason": "tool_use",
                "stop_sequence": None,
                "content": [{"type": "tool_use", "id": "tool", "name": name, "input": GROUND}],
            },
        )

    real = anthropic.Anthropic
    http = httpx.Client(transport=httpx.MockTransport(respond), trust_env=False)
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: real(http_client=http, **kw))
    provider = AnthropicClient(Settings(_env_file=None, anthropic_api_key="test"))
    assert provider.generate("test", []).model_dump() == GROUND
    provider.close()
