from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_envelope() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["code"] == 0
    assert body["msg"] == "ok"
    assert body["data"]["status"] == "ok"
    assert body["data"]["version"]
    assert body["data"]["env"]


def test_health_echoes_request_id() -> None:
    response = client.get("/api/health", headers={"X-Request-Id": "req-test-001"})

    assert response.status_code == 200
    assert response.json()["data"]["request_id"] == "req-test-001"
    assert response.headers["x-request-id"] == "req-test-001"


def test_unknown_route_returns_envelope() -> None:
    response = client.get("/api/__no_such_route__")

    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert "msg" in body