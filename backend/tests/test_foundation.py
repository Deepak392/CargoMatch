from fastapi.testclient import TestClient
from app.main import create_app
from app.api.routes import health
from app.core.config import Settings
from app.workers.tasks import ping

def test_info():
    response = TestClient(create_app()).get("/api/v1/info")
    assert response.json()["phase"] == 1
    assert response.headers["X-Correlation-ID"]

def test_health(monkeypatch):
    for name in ("postgres", "neo4j", "redis", "worker"):
        monkeypatch.setattr(health, name, lambda: True)
    client = TestClient(create_app())
    assert client.get("/health").status_code == 200
    monkeypatch.setattr(health, "redis", lambda: False)
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["dependencies"]["redis"] == "unavailable"

def test_error():
    response = TestClient(create_app()).get("/missing")
    assert response.status_code == 404
    assert response.json()["error"]["correlation_id"] == response.headers["X-Correlation-ID"]

def test_config():
    assert Settings(postgres_password="a@b").database_url.password == "a@b"

def test_ping():
    assert ping.run() == "pong"
