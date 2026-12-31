import pytest


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid", "hybrid_rerank"])
def test_valid_and_citations(client, mode):
    assert client.post("/ingest", json={}).status_code == 200
    res = client.post("/query", json={"query": "ERR_AUTH_4092", "retrieval_mode": mode, "top_k": 3})
    assert res.status_code == 200
    out = res.json()
    assert not out["abstained"] and out["verification"]["passed"]
    assert out["citations"][0]["chunk_id"] in out["answer"]
    assert (out["top_reranker_score"] is None) == (mode != "hybrid_rerank")
    assert out["latency"]["total_ms"] > 0


def test_abstain(client):
    question = {"query": "unrelatedxyz"}
    assert client.post("/query", json=question).json()["abstained"]
    client.post("/ingest", json={})
    out = client.post("/query", json=question).json()
    assert out["abstention_reason"] == "low_retrieval_confidence"
    assert out["citations"] == []
    assert client.app.state.services.llm.call_count == 0


def test_invalid(client):
    for payload in (
        {},
        {"query": " "},
        {"query": "hi", "top_k": 0},
        {"query": "hi", "retrieval_mode": "xyz"},
        {"query": "hi", "extra": "unexpected"},
    ):
        assert client.post("/query", json=payload).status_code == 422


def test_bad_output_and_provider_error(client, monkeypatch):
    client.post("/ingest", json={})
    llm = client.app.state.services.llm
    llm.behavior = "fabricated_quote"
    payload = {"query": "ERR_AUTH_4092"}
    out = client.post("/query", json=payload).json()
    assert out["abstention_reason"] == "citation_verification_failed"

    def fail(*args):
        raise RuntimeError("sensitive error")

    monkeypatch.setattr(llm, "generate", fail)
    res = client.post("/query", json=payload)
    assert res.status_code == 502 and "sensitive" not in res.text
