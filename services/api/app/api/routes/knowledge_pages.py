from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.admin_auth import require_admin

from app.db import fetch_all, fetch_one
from app.schemas.knowledge import (
    OCRPageBatch,
    OCRPageBatchResult,
    PageReviewInput,
    PageReviewResult,
    SourceRegistration,
    SourceRegistrationResult,
    SourceVersionRegistration,
    SourceVersionResult,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge"], dependencies=[Depends(require_admin)])


@router.post(
    "/sources",
    response_model=SourceRegistrationResult,
    status_code=status.HTTP_201_CREATED,
)
async def register_knowledge_source(payload: SourceRegistration) -> SourceRegistrationResult:
    try:
        row = await fetch_one(
            """
            INSERT INTO knowledge_sources (
                title, source_type, language_code, author, publisher, edition,
                publication_year, isbn, rights_status, rights_notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                payload.title, payload.source_type, payload.language_code,
                payload.author, payload.publisher, payload.edition,
                payload.publication_year, payload.isbn, payload.rights_status,
                payload.rights_notes,
            ),
        )
        if row is None:
            raise RuntimeError("The database did not return a source identifier.")
        return SourceRegistrationResult(source_id=str(row[0]))
    except (psycopg.Error, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge database is unavailable or its migration has not been applied.",
        ) from exc


@router.post(
    "/sources/{source_id}/versions",
    response_model=SourceVersionResult,
    status_code=status.HTTP_201_CREATED,
)
async def register_source_version(
    source_id: UUID, payload: SourceVersionRegistration
) -> SourceVersionResult:
    try:
        row = await fetch_one(
            """
            INSERT INTO knowledge_source_versions
                (source_id, version_label, file_sha256, page_count)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (source_id, file_sha256)
            DO UPDATE SET version_label = EXCLUDED.version_label
            RETURNING id
            """,
            (str(source_id), payload.version_label, payload.file_sha256.lower(), payload.page_count),
        )
        if row is None:
            raise RuntimeError("The database did not return a source version identifier.")
        return SourceVersionResult(source_version_id=str(row[0]))
    except psycopg.Error as exc:
        raise HTTPException(status_code=404, detail="Source not found or database unavailable.") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc


@router.post(
    "/versions/{version_id}/pages/ocr",
    response_model=OCRPageBatchResult,
    status_code=status.HTTP_200_OK,
)
async def save_ocr_page_batch(
    version_id: UUID, payload: OCRPageBatch
) -> OCRPageBatchResult:
    saved = 0
    try:
        for page in payload.pages:
            await fetch_one(
                """
                INSERT INTO knowledge_pages (
                    source_version_id, page_number, ocr_text, extraction_method,
                    review_status, page_metadata
                )
                VALUES (%s, %s, %s, %s, 'needs_review', %s)
                ON CONFLICT (source_version_id, page_number)
                DO UPDATE SET
                    ocr_text = EXCLUDED.ocr_text,
                    extraction_method = EXCLUDED.extraction_method,
                    page_metadata = EXCLUDED.page_metadata,
                    review_status = CASE
                        WHEN knowledge_pages.review_status = 'verified'
                        THEN knowledge_pages.review_status
                        ELSE 'needs_review'
                    END,
                    updated_at = now()
                RETURNING id
                """,
                (
                    str(version_id), page.page_number, page.ocr_text,
                    page.extraction_method, psycopg.types.json.Jsonb(page.page_metadata),
                ),
            )
            saved += 1
    except psycopg.Error as exc:
        raise HTTPException(
            status_code=503,
            detail="OCR pages could not be saved; verify the source version and database migration.",
        ) from exc
    return OCRPageBatchResult(saved=saved)


@router.post(
    "/pages/{page_id}/review",
    response_model=PageReviewResult,
)
async def review_knowledge_page(
    page_id: UUID, payload: PageReviewInput
) -> PageReviewResult:
    if payload.review_status == "verified" and not (payload.final_text or "").strip():
        raise HTTPException(
            status_code=422,
            detail="final_text is required before a page can be marked verified.",
        )
    try:
        row = await fetch_one(
            """
            UPDATE knowledge_pages
            SET review_status = %s,
                final_text = CASE
                    WHEN %s = 'verified' THEN %s
                    ELSE COALESCE(%s, final_text)
                END,
                reviewed_by = %s,
                reviewed_at = now(),
                page_metadata = page_metadata || %s,
                updated_at = now()
            WHERE id = %s
            RETURNING id, review_status
            """,
            (
                payload.review_status, payload.review_status, payload.final_text,
                payload.final_text, payload.reviewed_by,
                psycopg.types.json.Jsonb({"review_notes": payload.review_notes} if payload.review_notes else {}),
                str(page_id),
            ),
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Knowledge page not found.")
        return PageReviewResult(page_id=str(row[0]), review_status=row[1])
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc


@router.get("/versions/{version_id}/pages")
async def list_knowledge_pages(
    version_id: UUID,
    review_status: str | None = None,
    limit: int = 50,
    offset: int = 0,
):
    """Return a paginated review queue for one textbook version."""
    if limit < 1 or limit > 100 or offset < 0:
        raise HTTPException(status_code=422, detail="limit must be 1-100 and offset must be non-negative.")
    allowed = {"pending", "needs_review", "verified", "rejected"}
    if review_status is not None and review_status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid review_status.")
    try:
        if review_status:
            rows = await fetch_all(
                """
                SELECT id, page_number, ocr_text, final_text, review_status,
                       extraction_method, page_metadata, updated_at
                FROM knowledge_pages
                WHERE source_version_id = %s AND review_status = %s
                ORDER BY page_number
                LIMIT %s OFFSET %s
                """,
                (str(version_id), review_status, limit, offset),
            )
        else:
            rows = await fetch_all(
                """
                SELECT id, page_number, ocr_text, final_text, review_status,
                       extraction_method, page_metadata, updated_at
                FROM knowledge_pages
                WHERE source_version_id = %s
                ORDER BY page_number
                LIMIT %s OFFSET %s
                """,
                (str(version_id), limit, offset),
            )
        return {
            "items": [
                {
                    "page_id": str(row[0]),
                    "page_number": row[1],
                    "ocr_text": row[2],
                    "final_text": row[3],
                    "review_status": row[4],
                    "extraction_method": row[5],
                    "page_metadata": row[6],
                    "updated_at": row[7].isoformat() if row[7] else None,
                }
                for row in rows
            ],
            "limit": limit,
            "offset": offset,
        }
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc


@router.get("/versions/{version_id}/review-summary")
async def get_knowledge_review_summary(version_id: UUID):
    """Summarize OCR ingestion and human-review progress for a textbook version."""
    try:
        row = await fetch_one(
            """
            SELECT
                v.page_count,
                COUNT(p.id) AS imported_pages,
                COUNT(p.id) FILTER (WHERE p.review_status = 'needs_review') AS needs_review,
                COUNT(p.id) FILTER (WHERE p.review_status = 'verified') AS verified,
                COUNT(p.id) FILTER (WHERE p.review_status = 'rejected') AS rejected,
                COUNT(p.id) FILTER (WHERE p.review_status = 'pending') AS pending
            FROM knowledge_source_versions v
            LEFT JOIN knowledge_pages p ON p.source_version_id = v.id
            WHERE v.id = %s
            GROUP BY v.id, v.page_count
            """,
            (str(version_id),),
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Textbook version not found.")
        imported = int(row[1])
        expected = int(row[0])
        return {
            "expected_pages": expected,
            "imported_pages": imported,
            "missing_pages": max(expected - imported, 0),
            "needs_review": int(row[2]),
            "verified": int(row[3]),
            "rejected": int(row[4]),
            "pending": int(row[5]),
            "ingestion_complete": imported == expected,
            "human_review_complete": imported == expected and int(row[2]) == 0 and int(row[4]) == 0 and int(row[5]) == 0,
        }
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc
