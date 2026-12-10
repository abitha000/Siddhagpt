from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_storage_health_unconfigured(monkeypatch) -> None:
    monkeypatch.setattr(settings, "b2_endpoint_url", "")
    monkeypatch.setattr(settings, "b2_key_id", "")
    monkeypatch.setattr(settings, "b2_application_key", "")
    response = client.get("/health/storage")
    assert response.status_code == 503


def test_storage_download_url_requires_admin(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_api_key", "test-admin-secret")
    response = client.post("/v1/storage/download-url", json={"object_key": "textbooks/varmam.pdf"})
    assert response.status_code in (401, 403)


def test_storage_download_url_success(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_api_key", "test-admin-secret")
    monkeypatch.setattr(settings, "b2_endpoint_url", "https://s3.us-west-004.backblazeb2.com")
    monkeypatch.setattr(settings, "b2_bucket_name", "siddhagpt")
    monkeypatch.setattr(settings, "b2_key_id", "key-id")
    monkeypatch.setattr(settings, "b2_application_key", "app-key")
    monkeypatch.setattr(
        "app.api.routes.storage.generate_download_url",
        lambda object_key: f"https://s3.us-west-004.backblazeb2.com/siddhagpt/{object_key}?sig=123",
    )

    response = client.post(
        "/v1/storage/download-url",
        headers={"x-admin-api-key": "test-admin-secret"},
        json={"object_key": "textbooks/varmam.pdf"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["object_key"] == "textbooks/varmam.pdf"
    assert "sig=123" in data["url"]


def test_storage_rejects_path_traversal(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_api_key", "test-admin-secret")
    response = client.post(
        "/v1/storage/download-url",
        headers={"x-admin-api-key": "test-admin-secret"},
        json={"object_key": "../secret.pdf"},
    )
    assert response.status_code == 422
