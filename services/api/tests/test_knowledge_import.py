from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_b2_pdf_listing_requires_admin() -> None:
    response = client.get("/v1/knowledge/b2-objects")
    assert response.status_code in (401, 403)


def test_b2_pdf_listing_success(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_api_key", "test-secret")
    monkeypatch.setattr(
        "app.api.routes.knowledge_import.list_pdf_objects",
        lambda: [
            {
                "object_key": "books/siddha.pdf",
                "file_name": "siddha.pdf",
                "size_bytes": 1024,
                "last_modified": None,
                "etag": "abc123",
            }
        ],
    )
    response = client.get(
        "/v1/knowledge/b2-objects",
        headers={"x-admin-api-key": "test-secret"},
    )
    assert response.status_code == 200
    assert response.json()["count"] == 1
    assert response.json()["objects"][0]["object_key"] == "books/siddha.pdf"


def test_b2_import_rejects_non_pdf_and_traversal(monkeypatch) -> None:
    monkeypatch.setattr(settings, "admin_api_key", "test-secret")
    headers = {"x-admin-api-key": "test-secret"}
    non_pdf = client.post(
        "/v1/knowledge/import-b2",
        headers=headers,
        json={"object_key": "books/not-a-pdf.txt"},
    )
    traversal = client.post(
        "/v1/knowledge/import-b2",
        headers=headers,
        json={"object_key": "books/../private.pdf"},
    )
    assert non_pdf.status_code == 422
    assert traversal.status_code == 422
