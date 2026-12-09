from fastapi.testclient import TestClient
from app.main import app


def test_health():
    client = TestClient(app)
    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] in ("ok", "degraded")
    assert data["version"] == "0.1.0"
    assert "database" in data
    assert "worker" in data
    assert "worker_age_seconds" in data

    if data["status"] == "ok":
        assert data["database"] == "ok"
        assert data["worker"] == "ok"