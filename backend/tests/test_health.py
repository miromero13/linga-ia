from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_returns_stable_payload() -> None:
    assert client.get("/health").json() == {"status": "ok", "service": "lingaia-backend"}
