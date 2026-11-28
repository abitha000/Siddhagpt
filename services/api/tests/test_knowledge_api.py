from fastapi.testclient import TestClient

from app.db import fetch_one
from app.main import app

client = TestClient(app)


def test_database_health_requires_database_url(monkeypatch):
    from app.core import config
    monkeypatch.setattr(config.settings, "database_url", "")
    response = client.get("/health/database")
    assert response.status_code == 503
    assert "DATABASE_URL" in response.json()["detail"]


def test_database_health_reports_connection(monkeypatch):
    from app.core import config
    from app import db
    monkeypatch.setattr(config.settings, "database_url", "postgresql://test")
    async def ready():
        return True
    monkeypatch.setattr(db, "database_is_ready", ready)
    response = client.get("/health/database")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_source_registration_writes_metadata(monkeypatch):
    async def fake_fetch_one(query, params=()):
        assert "INSERT INTO knowledge_sources" in query
        assert params[0] == "Test Siddha text"
        assert params[8] == "unknown"
        return ("00000000-0000-0000-0000-000000000001",)

    monkeypatch.setattr("app.api.routes.knowledge.fetch_one", fake_fetch_one)
    response = client.post(
        "/v1/knowledge/sources",
        json={"title": "Test Siddha text", "source_type": "textbook"},
    )
    assert response.status_code == 201
    assert response.json()["source_id"] == "00000000-0000-0000-0000-000000000001"
    assert response.json()["ingestion_status"] == "registered"


def test_source_registration_rejects_invalid_rights(monkeypatch):
    response = client.post(
        "/v1/knowledge/sources",
        json={
            "title": "Test",
            "source_type": "textbook",
            "rights_status": "free_to_use",
        },
    )
    assert response.status_code == 422
