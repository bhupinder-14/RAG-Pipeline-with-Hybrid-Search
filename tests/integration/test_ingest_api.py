from fastapi.testclient import TestClient

from src.api.main import create_app
from tests.conftest import offline


def test_health_reingest_and_restart(client, config):
    assert client.get("/health/live").json() == {"status": "alive"}
    assert client.get("/health/ready").json()["chunks"] == 0
    for _ in range(2):
        res = client.post("/ingest", json={"corpus_dir": "data/corpus", "rebuild": True})
        assert res.status_code == 200 and res.json()["documents_processed"] == 32
        assert res.json()["chunks_indexed"] == 61
        assert client.get("/documents").json()["total_chunks"] == 61
    with TestClient(create_app(config, offline)) as restarted:
        assert restarted.get("/health/ready").json()["chunks"] == 61
        assert restarted.get("/documents").json()["total_documents"] == 32
        res = restarted.post("/query", json={"query": "ERR_AUTH_4092"})
        assert res.json()["citations"]


def test_upload_and_stale_point_cleanup(client):
    for body, n in [
        (b"# Cache\n## TTL\nfive seconds\n## Cost\nfree credits", 2),
        (b"five seconds", 1),
    ]:
        res = client.post("/ingest", files={"files": ("cache.md", body)})
        assert res.status_code == 200 and res.json()["chunks_indexed"] == n
        assert client.get("/health/ready").json()["chunks"] == n
    assert (
        client.post("/ingest", json={"corpus_dir": "data/corpus/adrs", "rebuild": False}).json()[
            "chunks_indexed"
        ]
        == 15
    )
    assert (
        client.post("/ingest", json={"corpus_dir": "data/corpus/adrs"}).json()["chunks_indexed"]
        == 14
    )


def test_reject_bad_paths_and_content(client):
    for name in ("../cache.md", "test.exe", "bad.pdf"):
        assert client.post("/ingest", files={"files": (name, b"not a pdf")}).status_code == 422
    for job in ({"corpus_dir": "."}, {"corpus_dir": "missing"}, {"rebuild": "yes"}):
        assert client.post("/ingest", json=job).status_code == 422
    assert client.get("/documents").json()["total_chunks"] == 0


def test_same_count_drift_and_recovery(client):
    client.post("/ingest", json={})
    dense = client.app.state.services.index.retriever.dense
    key = next(iter(dense.snapshot()))
    dense.client.set_payload(dense.collection, {"text": "unexpected"}, points=[key])
    assert client.get("/health/ready").status_code == 503
    assert client.post("/query", json={"query": "Redis"}).status_code == 503
    assert client.post("/ingest", json={}).status_code == 200
    assert client.get("/health/ready").status_code == 200


def test_connection_failure(client, monkeypatch):
    def fail():
        raise ConnectionError

    monkeypatch.setattr(client.app.state.services.index.retriever.dense, "snapshot", fail)
    assert client.get("/health/ready").status_code == 503
    assert client.get("/health/live").status_code == 200


def test_partial_write(client, monkeypatch):
    from src.retrieval.bm25 import BM25Index

    def fail(*args):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(BM25Index, "save", fail)
        assert client.post("/ingest", json={}).status_code == 503
    assert client.get("/health/ready").status_code == 503
    assert client.post("/ingest", json={}).status_code == 200
    assert client.get("/health/ready").status_code == 200
