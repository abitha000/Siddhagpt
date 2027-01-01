import asyncio
import hashlib
import io
import logging
import time
from pathlib import PurePosixPath
from uuid import UUID

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from pypdf import PdfReader
from psycopg.types.json import Jsonb

from app.core.admin_auth import require_admin
from app.core.config import settings
from app.core.ocr import is_ocr_configured, ocr_model, ocr_page_with_gemini
from app.core.storage import download_object_bytes, list_pdf_objects
from app.db import fetch_all, fetch_one

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge", tags=["knowledge-import"], dependencies=[Depends(require_admin)])

MAX_PDF_BYTES = 100 * 1024 * 1024
PAGE_BATCH_SIZE = 20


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


def _read_pdf(pdf_bytes: bytes) -> PdfReader:
    return PdfReader(io.BytesIO(pdf_bytes), strict=False)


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
async def start_b2_import(payload: B2ImportRequest) -> dict:
    """Create a durable, resumable import job. Page extraction is performed in short batches."""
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
        reader = await asyncio.to_thread(_read_pdf, pdf_bytes)
        page_count = len(reader.pages)
    except Exception as exc:
        logger.warning("PDF inspection failed: %s", type(exc).__name__)
        raise HTTPException(status_code=422, detail="PDF could not be parsed. It may be damaged or encrypted.") from exc
    if page_count == 0:
        raise HTTPException(status_code=422, detail="PDF contains no pages.")

    digest = hashlib.sha256(pdf_bytes).hexdigest()
    filename = PurePosixPath(payload.object_key).name
    title = (payload.title or filename.rsplit(".", 1)[0]).strip()
    try:
        source_row = await fetch_one(
            """
            INSERT INTO knowledge_sources (
                title, source_type, language_code, author, rights_status,
                original_filename, original_sha256, storage_key, metadata
            )
            VALUES (%s, 'textbook', 'ta', %s, %s, %s, %s, %s, %s)
            ON CONFLICT (original_sha256) WHERE original_sha256 IS NOT NULL
            DO UPDATE SET title = EXCLUDED.title, original_filename = EXCLUDED.original_filename,
                storage_key = EXCLUDED.storage_key, rights_status = EXCLUDED.rights_status,
                updated_at = now()
            RETURNING id
            """,
            (title, payload.author, payload.rights_status, filename, digest, payload.object_key,
             Jsonb({"storage_provider": "backblaze-b2"})),
        )
        if source_row is None:
            raise RuntimeError("Source registration returned no ID.")
        source_id = str(source_row[0])

        version_row = await fetch_one(
            """
            INSERT INTO knowledge_source_versions (source_id, version_label, file_sha256, page_count, ingestion_status)
            VALUES (%s, 'original', %s, %s, 'extracting')
            ON CONFLICT (source_id, file_sha256)
            DO UPDATE SET page_count = EXCLUDED.page_count, ingestion_status = 'extracting', ingestion_error = NULL
            RETURNING id
            """,
            (source_id, digest, page_count),
        )
        if version_row is None:
            raise RuntimeError("Source version registration returned no ID.")
        version_id = str(version_row[0])

        job_row = await fetch_one(
            """
            INSERT INTO ingestion_jobs (source_version_id, stage, status, progress_total, progress_done, cursor, started_at)
            VALUES (%s, 'extract', 'queued', %s, 0, %s, now())
            RETURNING id
            """,
            (version_id, page_count, Jsonb({"object_key": payload.object_key, "sha256": digest, "title": title,
                                            "file_name": filename, "source_id": source_id})),
        )
        if job_row is None:
            raise RuntimeError("Import job could not be created.")
        return {"status": "queued", "job_id": str(job_row[0]), "title": title, "page_count": page_count,
                "pages_done": 0, "pages_total": page_count}
    except Exception as exc:
        logger.exception("Knowledge import job creation failed")
        raise HTTPException(status_code=503, detail="PDF was inspected, but its import job could not be saved.") from exc


@router.get("/import-jobs/{job_id}")
async def get_import_job(job_id: UUID) -> dict:
    row = await fetch_one(
        """
        SELECT j.id, j.status, j.progress_done, j.progress_total, j.error_message,
               j.cursor, v.id, v.ingestion_status, v.ingestion_error
        FROM ingestion_jobs j
        JOIN knowledge_source_versions v ON v.id = j.source_version_id
        WHERE j.id = %s
        """,
        (str(job_id),),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Import job not found.")
    cursor = row[5] or {}
    counts = await fetch_one(
        """
        SELECT COUNT(*) FILTER (WHERE COALESCE(final_text, extracted_text, ocr_text, '') <> ''),
               COUNT(*) FILTER (WHERE COALESCE(final_text, extracted_text, ocr_text, '') = '')
        FROM knowledge_pages WHERE source_version_id = %s
        """,
        (str(row[6]),),
    )
    return {"job_id": str(row[0]), "status": row[1], "pages_done": row[2], "pages_total": row[3],
            "error": row[4] or row[8], "title": cursor.get("title", "PDF import"),
            "source_version_id": str(row[6]), "pages_with_selectable_text": counts[0] if counts else 0,
            "pages_requiring_ocr": counts[1] if counts else 0, "ocr_configured": is_ocr_configured()}


@router.post("/import-jobs/{job_id}/process")
async def process_import_job(job_id: UUID) -> dict:
    """Process one bounded page batch. The dashboard calls this repeatedly until completion."""
    job = await fetch_one(
        """
        SELECT j.status, j.progress_done, j.progress_total, j.cursor, j.source_version_id
        FROM ingestion_jobs j WHERE j.id = %s
        """,
        (str(job_id),),
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Import job not found.")
    status_value, done, total, cursor, version_id = job
    if status_value in {"completed", "failed", "cancelled"}:
        return await get_import_job(job_id)
    cursor = cursor or {}

    try:
        pdf_bytes = await asyncio.to_thread(download_object_bytes, cursor["object_key"])
        if len(pdf_bytes) > MAX_PDF_BYTES or not pdf_bytes.startswith(b"%PDF"):
            raise RuntimeError("The stored B2 object is no longer a valid supported PDF.")
        reader = await asyncio.to_thread(_read_pdf, pdf_bytes)
        if len(reader.pages) != total or hashlib.sha256(pdf_bytes).hexdigest() != cursor["sha256"]:
            raise RuntimeError("The B2 PDF changed after this import job was created.")

        start = int(done)
        stop = min(start + PAGE_BATCH_SIZE, int(total))
        # Skip pages that already have text (from a PDF text layer or earlier OCR).
        # This keeps re-imports and retried jobs cheap and safe.
        existing_rows = await fetch_all(
            """
            SELECT page_number FROM knowledge_pages
            WHERE source_version_id = %s AND page_number BETWEEN %s AND %s
              AND COALESCE(final_text, extracted_text, ocr_text, '') <> ''
            """,
            (str(version_id), start + 1, stop),
        )
        pages_with_text = {int(row[0]) for row in existing_rows}
        ocr_available = is_ocr_configured()
        batch_started = time.monotonic()
        new_done = start
        ocr_pages_processed = 0
        for index in range(start, stop):
            page_number = index + 1
            if page_number in pages_with_text:
                new_done = page_number
                continue
            page_text = (await asyncio.to_thread(lambda i=index: (reader.pages[i].extract_text() or "").strip()))
            ocr_text: str | None = None
            if not page_text and ocr_available:
                # OCR calls are slow. Stop this batch early so the request stays short
                # and the dashboard can call us again to continue from here.
                if ocr_pages_processed >= 1 and (time.monotonic() - batch_started) >= settings.ocr_batch_seconds:
                    break
                ocr_text = (await ocr_page_with_gemini(pdf_bytes, index)) or None
                ocr_pages_processed += 1
            if page_text:
                extraction_method = "pypdf-text"
                review_status = "needs_review"
                metadata = {"text_extracted": True, "requires_ocr": False}
            elif ocr_text:
                extraction_method = "gemini-vision-ocr"
                review_status = "needs_review"
                metadata = {"text_extracted": True, "requires_ocr": True, "ocr_completed": True,
                            "ocr_engine": "gemini-vision", "ocr_model": ocr_model()}
            else:
                extraction_method = "gemini-vision-ocr" if ocr_available else "none"
                review_status = "pending"
                metadata = {"text_extracted": False, "requires_ocr": True, "ocr_completed": False,
                            "ocr_configured": ocr_available}
            await fetch_one(
                """
                INSERT INTO knowledge_pages (
                    source_version_id, page_number, extracted_text, ocr_text,
                    extraction_method, review_status, page_metadata
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (source_version_id, page_number)
                DO UPDATE SET extracted_text = COALESCE(EXCLUDED.extracted_text, knowledge_pages.extracted_text),
                    ocr_text = COALESCE(EXCLUDED.ocr_text, knowledge_pages.ocr_text),
                    extraction_method = EXCLUDED.extraction_method,
                    page_metadata = knowledge_pages.page_metadata || EXCLUDED.page_metadata,
                    review_status = CASE WHEN knowledge_pages.review_status = 'verified'
                        THEN knowledge_pages.review_status ELSE EXCLUDED.review_status END,
                    updated_at = now()
                RETURNING id
                """,
                (str(version_id), page_number, page_text or None, ocr_text, extraction_method,
                 review_status, Jsonb(metadata)),
            )
            new_done = page_number

        finished = new_done >= int(total)
        await fetch_one(
            """
            UPDATE ingestion_jobs
            SET progress_done = %s, status = %s, completed_at = CASE WHEN %s THEN now() ELSE NULL END
            WHERE id = %s RETURNING id
            """,
            (new_done, "completed" if finished else "running", finished, str(job_id)),
        )
        if finished:
            await fetch_one(
                "UPDATE knowledge_source_versions SET ingestion_status = 'needs_review' WHERE id = %s RETURNING id",
                (str(version_id),),
            )
        return {"job_id": str(job_id), "status": "completed" if finished else "running",
                "pages_done": new_done, "pages_total": total, "batch_size": new_done - start,
                "ocr_pages_processed": ocr_pages_processed, "ocr_configured": ocr_available,
                "title": cursor.get("title", "PDF import")}
    except Exception as exc:
        logger.exception("Knowledge import batch failed for job %s", job_id)
        message = f"{type(exc).__name__}: {str(exc)[:300]}"
        await fetch_one(
            "UPDATE ingestion_jobs SET status = 'failed', error_message = %s, completed_at = now() WHERE id = %s RETURNING id",
            (message, str(job_id)),
        )
        await fetch_one(
            "UPDATE knowledge_source_versions SET ingestion_status = 'failed', ingestion_error = %s WHERE id = %s RETURNING id",
            (message, str(version_id)),
        )
        raise HTTPException(status_code=503, detail="Import batch failed. Check the job details for the error.") from exc
