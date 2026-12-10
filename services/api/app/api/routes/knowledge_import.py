import asyncio
import hashlib
import io
import logging
from pathlib import PurePosixPath

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from pypdf import PdfReader
from psycopg.types.json import Jsonb

from app.core.admin_auth import require_admin
from app.core.storage import download_object_bytes, list_pdf_objects
from app.db import fetch_one

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge", tags=["knowledge-import"], dependencies=[Depends(require_admin)])

MAX_PDF_BYTES = 100 * 1024 * 1024


class B2ImportRequest(BaseModel):
    object_key: str = Field(min_length=1, max_length=1024)
    title: str | None = Field(default=None, max_length=500)
    author: str | None = Field(default=None, max_length=500)
    rights_status: str = Field(default="unknown")

    @field_validator("object_key")
    @classmethod
    def validate_object_key(cls, value: str) -> str:
        if value.startswith("/") or "\\" in value or ".." in PurePosixPath(value).parts:
            raise ValueError("Invalid object key.")
        if not value.lower().endswith(".pdf"):
            raise ValueError("Only PDF files can be imported.")
        return value

    @field_validator("rights_status")
    @classmethod
    def validate_rights_status(cls, value: str) -> str:
        if value not in {"public_domain", "licensed", "permission_granted", "restricted", "unknown"}:
            raise ValueError("Invalid rights status.")
        return value


def _extract_pdf_pages(pdf_bytes: bytes) -> list[str]:
    reader = PdfReader(io.BytesIO(pdf_bytes), strict=False)
    return [(page.extract_text() or "").strip() for page in reader.pages]


@router.get("/b2-objects")
async def get_b2_pdf_objects() -> dict:
    """List existing PDFs in B2. Does not download, modify, or delete objects."""
    try:
        objects = await asyncio.to_thread(list_pdf_objects)
        return {"count": len(objects), "objects": objects}
    except (BotoCoreError, ClientError, RuntimeError) as exc:
        logger.warning("B2 object listing failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Could not list PDFs in Backblaze B2.") from exc


@router.post("/import-b2")
async def import_existing_b2_pdf(payload: B2ImportRequest) -> dict:
    """Register one existing B2 PDF and extract its selectable text page by page."""
    try:
        pdf_bytes = await asyncio.to_thread(download_object_bytes, payload.object_key)
    except (BotoCoreError, ClientError, RuntimeError) as exc:
        logger.warning("B2 PDF download failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Could not download the selected B2 PDF.") from exc

    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds the 100 MB import limit.")
    if not pdf_bytes.startswith(b"%PDF"):
        raise HTTPException(status_code=415, detail="The selected B2 object is not a valid PDF.")

    try:
        pages = await asyncio.to_thread(_extract_pdf_pages, pdf_bytes)
    except Exception as exc:
        logger.warning("PDF extraction failed: %s", type(exc).__name__)
        raise HTTPException(status_code=422, detail="PDF could not be parsed. It may be damaged or encrypted.") from exc

    if not pages:
        raise HTTPException(status_code=422, detail="PDF contains no pages.")

    digest = hashlib.sha256(pdf_bytes).hexdigest()
    filename = PurePosixPath(payload.object_key).name
    title = (payload.title or filename.rsplit(".", 1)[0]).strip()
    source_type = "textbook"
    try:
        source_row = await fetch_one(
            """
            INSERT INTO knowledge_sources (
                title, source_type, language_code, author, rights_status,
                original_filename, original_sha256, storage_key, metadata
            )
            VALUES (%s, %s, 'ta', %s, %s, %s, %s, %s, %s)
            ON CONFLICT (original_sha256) WHERE original_sha256 IS NOT NULL
            DO UPDATE SET
                title = EXCLUDED.title,
                original_filename = EXCLUDED.original_filename,
                storage_key = EXCLUDED.storage_key,
                updated_at = now()
            RETURNING id
            """,
            (title, source_type, payload.author, payload.rights_status, filename, digest, payload.object_key,
             Jsonb({"storage_provider": "backblaze-b2"})),
        )
        if source_row is None:
            raise RuntimeError("Source registration returned no ID.")
        source_id = str(source_row[0])

        version_row = await fetch_one(
            """
            INSERT INTO knowledge_source_versions (source_id, version_label, file_sha256, page_count)
            VALUES (%s, 'original', %s, %s)
            ON CONFLICT (source_id, file_sha256)
            DO UPDATE SET page_count = EXCLUDED.page_count
            RETURNING id
            """,
            (source_id, digest, len(pages)),
        )
        if version_row is None:
            raise RuntimeError("Source version registration returned no ID.")
        version_id = str(version_row[0])

        imported = 0
        text_pages = 0
        for page_number, page_text in enumerate(pages, start=1):
            review_status = "needs_review" if page_text else "pending"
            await fetch_one(
                """
                INSERT INTO knowledge_pages (
                    source_version_id, page_number, extracted_text, extraction_method,
                    review_status, page_metadata
                )
                VALUES (%s, %s, %s, 'pypdf-text', %s, %s)
                ON CONFLICT (source_version_id, page_number)
                DO UPDATE SET
                    extracted_text = EXCLUDED.extracted_text,
                    extraction_method = EXCLUDED.extraction_method,
                    review_status = CASE
                        WHEN knowledge_pages.review_status = 'verified'
                        THEN knowledge_pages.review_status
                        ELSE EXCLUDED.review_status
                    END,
                    updated_at = now()
                RETURNING id
                """,
                (version_id, page_number, page_text or None, review_status,
                 Jsonb({"text_extracted": bool(page_text), "requires_ocr": not bool(page_text)})),
            )
            imported += 1
            text_pages += bool(page_text)

        return {
            "status": "imported",
            "title": title,
            "file_name": filename,
            "object_key": payload.object_key,
            "source_id": source_id,
            "source_version_id": version_id,
            "sha256": digest,
            "page_count": len(pages),
            "pages_saved": imported,
            "pages_with_selectable_text": text_pages,
            "pages_requiring_ocr": len(pages) - text_pages,
            "note": "Original B2 PDF was not modified. Scanned pages need OCR before they become searchable.",
        }
    except Exception as exc:
        logger.exception("Knowledge import failed")
        raise HTTPException(status_code=503, detail="PDF was read, but its knowledge records could not be saved. Verify the database migration.") from exc
