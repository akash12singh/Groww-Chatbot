from fastapi.testclient import TestClient

from app.main import app


def test_health():
    with TestClient(app) as client:  # context manager triggers the lifespan check
        response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model"]
    assert body["embedding_model"] == "all-MiniLM-L6-v2"
