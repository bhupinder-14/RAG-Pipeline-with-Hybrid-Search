def test_home(client):
    page = client.get("/")
    assert "text/html" in page.headers["content-type"]
    assert "Ask the knowledge base" in page.text
    assert all(
        f"'{endpoint}'" in page.text
        for endpoint in ("/ingest", "/documents", "/health/ready", "/query")
    )
    assert set(client.get("/openapi.json").json()["paths"]) == {
        "/ingest",
        "/documents",
        "/health/ready",
        "/health/live",
        "/query",
    }
