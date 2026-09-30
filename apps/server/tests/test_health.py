from fastapi.testclient import TestClient

from app.main import app


def test_health_ok():
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_openapi_available():
    client = TestClient(app)
    resp = client.get("/api/openapi.json")
    assert resp.status_code == 200
    assert "/api/auth/login" in resp.json()["paths"]
