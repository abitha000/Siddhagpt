from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_knowledge_routes_fail_closed_when_admin_key_missing(monkeypatch):
    monkeypatch.setattr(settings, "admin_api_key", "")
    response = client.post(
        "/v1/knowledge/sources",
        json={"title": "Test", "source_type": "textbook"},
    )
    assert response.status_code == 503


def test_knowledge_routes_reject_invalid_admin_key(monkeypatch):
    monkeypatch.setattr(settings, "admin_api_key", "correct-secret")
    response = client.post(
        "/v1/knowledge/sources",
        headers={"x-admin-api-key": "wrong-secret"},
        json={"title": "Test", "source_type": "textbook"},
    )
    assert response.status_code == 401
