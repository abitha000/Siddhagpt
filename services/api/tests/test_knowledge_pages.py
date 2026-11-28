from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, headers={"x-admin-api-key": "test-secret"})
SOURCE_VERSION = "00000000-0000-0000-0000-000000000002"
PAGE_ID = "00000000-0000-0000-0000-000000000003"


def test_register_source_version(monkeypatch):
    import app.api.routes.knowledge_pages as module

    async def fake_fetch_one(query, params=()):
        assert "knowledge_source_versions" in query
        assert params[1] == "original"
        assert params[2] == "a" * 64
        return (SOURCE_VERSION,)

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    response = client.post(
        "/v1/knowledge/sources/00000000-0000-0000-0000-000000000001/versions",
        json={"file_sha256": "a" * 64, "page_count": 222},
    )
    assert response.status_code == 201
    assert response.json()["source_version_id"] == SOURCE_VERSION


def test_ocr_batch_saved_as_needs_review(monkeypatch):
    import app.api.routes.knowledge_pages as module

    calls = []

    async def fake_fetch_one(query, params=()):
        calls.append((query, params))
        return (PAGE_ID,)

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    response = client.post(
        f"/v1/knowledge/versions/{SOURCE_VERSION}/pages/ocr",
        json={"pages": [
            {"page_number": 1, "ocr_text": "வர்மம்", "extraction_method": "tesseract-tam-eng"},
            {"page_number": 2, "ocr_text": "அடங்கல்"},
        ]},
    )
    assert response.status_code == 200
    assert response.json() == {"saved": 2, "review_status": "needs_review"}
    assert len(calls) == 2
    assert all("'needs_review'" in q for q, _ in calls)


def test_page_cannot_be_verified_without_final_text():
    response = client.post(
        f"/v1/knowledge/pages/{PAGE_ID}/review",
        json={"review_status": "verified", "reviewed_by": "reviewer"},
    )
    assert response.status_code == 422


def test_page_review_saves_verified_final_text(monkeypatch):
    import app.api.routes.knowledge_pages as module

    async def fake_fetch_one(query, params=()):
        assert "UPDATE knowledge_pages" in query
        assert params[0] == "verified"
        assert params[2] == "திருத்தப்பட்ட உரை"
        return (PAGE_ID, "verified")

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    response = client.post(
        f"/v1/knowledge/pages/{PAGE_ID}/review",
        json={
            "review_status": "verified",
            "final_text": "திருத்தப்பட்ட உரை",
            "reviewed_by": "Tamil reviewer",
        },
    )
    assert response.status_code == 200
    assert response.json() == {"page_id": PAGE_ID, "review_status": "verified"}


def test_invalid_ocr_page_number_rejected():
    response = client.post(
        f"/v1/knowledge/versions/{SOURCE_VERSION}/pages/ocr",
        json={"pages": [{"page_number": 0, "ocr_text": "வர்மம்"}]},
    )
    assert response.status_code == 422


def test_review_queue_returns_paginated_pages(monkeypatch):
    import app.api.routes.knowledge_pages as module

    async def fake_fetch_all(query, params=()):
        assert "ORDER BY page_number" in query
        assert "LIMIT %s OFFSET %s" in query
        assert params == (SOURCE_VERSION, "needs_review", 10, 20)
        return [(PAGE_ID, 21, "OCR உரை", None, "needs_review", "tesseract-tam-eng", {}, None)]

    monkeypatch.setattr(module, "fetch_all", fake_fetch_all)
    response = client.get(
        f"/v1/knowledge/versions/{SOURCE_VERSION}/pages",
        params={"review_status": "needs_review", "limit": 10, "offset": 20},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["page_number"] == 21
    assert body["items"][0]["ocr_text"] == "OCR உரை"
    assert body["items"][0]["review_status"] == "needs_review"
    assert body["limit"] == 10 and body["offset"] == 20


def test_review_queue_rejects_invalid_pagination():
    response = client.get(
        f"/v1/knowledge/versions/{SOURCE_VERSION}/pages",
        params={"limit": 101},
    )
    assert response.status_code == 422


def test_review_summary_reports_missing_and_unreviewed_pages(monkeypatch):
    import app.api.routes.knowledge_pages as module

    async def fake_fetch_one(query, params=()):
        assert "COUNT(p.id) FILTER" in query
        assert params == (SOURCE_VERSION,)
        return (222, 200, 180, 15, 2, 3)

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    response = client.get(f"/v1/knowledge/versions/{SOURCE_VERSION}/review-summary")
    assert response.status_code == 200
    assert response.json() == {
        "expected_pages": 222,
        "imported_pages": 200,
        "missing_pages": 22,
        "needs_review": 180,
        "verified": 15,
        "rejected": 2,
        "pending": 3,
        "ingestion_complete": False,
        "human_review_complete": False,
    }
