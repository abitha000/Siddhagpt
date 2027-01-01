import asyncio
import hashlib
import io

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from app.core import ocr
from app.core.config import settings
from app.main import app

client = TestClient(app, headers={"x-admin-api-key": "test-secret"})
JOB_ID = "00000000-0000-0000-0000-000000000010"
VERSION_ID = "00000000-0000-0000-0000-000000000020"
SOURCE_ID = "00000000-0000-0000-0000-000000000030"
PAGE_ID = "00000000-0000-0000-0000-000000000040"


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=400)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_ocr_sends_page_image_to_gemini_and_strips_code_fence(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-gemini-key")

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "```\nவர்மம்\n```"}]}}]}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            assert "x-goog-api-key" in headers and headers["x-goog-api-key"] == "test-gemini-key"
            parts = json["contents"][0]["parts"]
            assert parts[0]["text"]
            assert parts[1]["inline_data"]["mime_type"] == "image/png"
            assert parts[1]["inline_data"]["data"]
            return FakeResponse()

    monkeypatch.setattr(ocr.httpx, "AsyncClient", FakeAsyncClient)
    assert asyncio.run(ocr.ocr_png_with_gemini(b"fake-png")) == "வர்மம்"


def test_render_pdf_page_returns_png():
    png = ocr.render_pdf_page_png(_blank_pdf_bytes(), 0, 1.0)
    assert png.startswith(b"\x89PNG")


def test_import_job_runs_ocr_for_scanned_pages(monkeypatch):
    import app.api.routes.knowledge_import as module

    pdf_bytes = _blank_pdf_bytes()
    digest = hashlib.sha256(pdf_bytes).hexdigest()
    page_calls = []
    ocr_calls = []

    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(module, "download_object_bytes", lambda key: pdf_bytes)

    async def fake_ocr(pdf, index):
        ocr_calls.append(index)
        return "OCR உரை"

    monkeypatch.setattr(module, "ocr_page_with_gemini", fake_ocr)

    async def fake_fetch_one(query, params=()):
        if "FROM ingestion_jobs j WHERE j.id" in query:
            return ("queued", 0, 1, {"object_key": "books/scan.pdf", "sha256": digest, "title": "Scan"}, VERSION_ID)
        if "INSERT INTO knowledge_pages" in query:
            page_calls.append(params)
            return (PAGE_ID,)
        return (JOB_ID,)

    async def fake_fetch_all(query, params=()):
        assert "SELECT page_number FROM knowledge_pages" in query
        return []

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    monkeypatch.setattr(module, "fetch_all", fake_fetch_all)

    response = client.post(f"/v1/knowledge/import-jobs/{JOB_ID}/process")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["ocr_pages_processed"] == 1
    assert ocr_calls == [0]
    assert len(page_calls) == 1
    assert page_calls[0][3] == "OCR உரை"
    assert page_calls[0][4] == "gemini-vision-ocr"
    assert page_calls[0][5] == "needs_review"


def test_import_job_skips_pages_that_already_have_text(monkeypatch):
    import app.api.routes.knowledge_import as module

    pdf_bytes = _blank_pdf_bytes()
    digest = hashlib.sha256(pdf_bytes).hexdigest()

    monkeypatch.setattr(settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(module, "download_object_bytes", lambda key: pdf_bytes)

    async def fail_ocr(pdf, index):
        raise AssertionError("OCR must not run for pages that already have text")

    monkeypatch.setattr(module, "ocr_page_with_gemini", fail_ocr)

    async def fake_fetch_one(query, params=()):
        if "FROM ingestion_jobs j WHERE j.id" in query:
            return ("running", 0, 1, {"object_key": "books/scan.pdf", "sha256": digest, "title": "Scan"}, VERSION_ID)
        return (JOB_ID,)

    async def fake_fetch_all(query, params=()):
        return [(1,)]

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    monkeypatch.setattr(module, "fetch_all", fake_fetch_all)

    response = client.post(f"/v1/knowledge/import-jobs/{JOB_ID}/process")
    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["ocr_pages_processed"] == 0


def test_list_knowledge_versions(monkeypatch):
    import app.api.routes.knowledge_review as module

    async def fake_fetch_all(query, params=()):
        assert "FROM knowledge_source_versions" in query
        return [(VERSION_ID, SOURCE_ID, "சூல் மருத்துவம்", "licensed", "needs_review", 361, 0, 361, 0, 0, 361)]

    monkeypatch.setattr(module, "fetch_all", fake_fetch_all)
    response = client.get("/v1/knowledge/versions")
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["title"] == "சூல் மருத்துவம்"
    assert item["rights_status"] == "licensed"
    assert item["needs_review"] == 361
    assert item["verified"] == 0


def test_update_source_rights(monkeypatch):
    import app.api.routes.knowledge_review as module

    async def fake_fetch_one(query, params=()):
        assert "UPDATE knowledge_sources" in query
        assert params == ("permission_granted", SOURCE_ID)
        return (SOURCE_ID, "permission_granted")

    monkeypatch.setattr(module, "fetch_one", fake_fetch_one)
    ok = client.put(f"/v1/knowledge/sources/{SOURCE_ID}/rights", json={"rights_status": "permission_granted"})
    bad = client.put(f"/v1/knowledge/sources/{SOURCE_ID}/rights", json={"rights_status": "made_up"})
    assert ok.status_code == 200
    assert ok.json()["rights_status"] == "permission_granted"
    assert bad.status_code == 422


def test_verify_all_pages_with_text(monkeypatch):
    import app.api.routes.knowledge_review as module

    async def fake_fetch_all(query, params=()):
        assert "UPDATE knowledge_pages" in query
        assert "review_status = 'verified'" in query
        assert params == ("admin", VERSION_ID)
        return [(PAGE_ID,), (PAGE_ID,)]

    monkeypatch.setattr(module, "fetch_all", fake_fetch_all)
    response = client.post(f"/v1/knowledge/versions/{VERSION_ID}/pages/verify-all", json={"reviewed_by": "admin"})
    assert response.status_code == 200
    assert response.json() == {"version_id": VERSION_ID, "verified": 2}


def test_review_endpoints_require_admin():
    unauthenticated = TestClient(app)
    assert unauthenticated.get("/v1/knowledge/versions").status_code in (401, 403)
    assert unauthenticated.put(f"/v1/knowledge/sources/{SOURCE_ID}/rights", json={"rights_status": "licensed"}).status_code in (401, 403)
    assert unauthenticated.post(f"/v1/knowledge/versions/{VERSION_ID}/pages/verify-all", json={"reviewed_by": "admin"}).status_code in (401, 403)
