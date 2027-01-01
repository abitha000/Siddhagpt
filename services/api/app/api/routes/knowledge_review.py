"""Admin endpoints for library listing, rights updates and bulk page verification."""
from __future__ import annotations

from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.admin_auth import require_admin
from app.db import fetch_all, fetch_one
from app.schemas.knowledge import RightsStatus

router = APIRouter(prefix="/knowledge", tags=["knowledge-review"], dependencies=[Depends(require_admin)])


class RightsUpdateInput(BaseModel):
    rights_status: RightsStatus


class VerifyAllInput(BaseModel):
    reviewed_by: str = Field(min_length=1, max_length=200)


@router.get("/versions")
async def list_knowledge_versions() -> dict:
    """List imported books with page review counts for the admin dashboard."""
    try:
        rows = await fetch_all(
            """
            SELECT v.id, v.source_id, s.title, s.rights_status, v.ingestion_status, v.page_count,
                   COUNT(p.id) FILTER (WHERE p.review_status = 'verified'),
                   COUNT(p.id) FILTER (WHERE p.review_status = 'needs_review'),
                   COUNT(p.id) FILTER (WHERE p.review_status = 'pending'),
                   COUNT(p.id) FILTER (WHERE p.review_status = 'rejected'),
                   COUNT(p.id)
            FROM knowledge_source_versions v
            JOIN knowledge_sources s ON s.id = v.source_id
            LEFT JOIN knowledge_pages p ON p.source_version_id = v.id
            GROUP BY v.id, s.id
            ORDER BY v.created_at DESC
            """
        )
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc
    return {
        "items": [
            {
                "version_id": str(row[0]),
                "source_id": str(row[1]),
                "title": row[2],
                "rights_status": row[3],
                "ingestion_status": row[4],
                "page_count": int(row[5] or 0),
                "verified": int(row[6]),
                "needs_review": int(row[7]),
                "pending": int(row[8]),
                "rejected": int(row[9]),
                "imported_pages": int(row[10]),
            }
            for row in rows
        ]
    }


@router.put("/sources/{source_id}/rights")
async def update_source_rights(source_id: UUID, payload: RightsUpdateInput) -> dict:
    """Change a book's rights status. Only allowed statuses can be used for retrieval."""
    try:
        row = await fetch_one(
            """
            UPDATE knowledge_sources
            SET rights_status = %s, updated_at = now()
            WHERE id = %s
            RETURNING id, rights_status
            """,
            (payload.rights_status, str(source_id)),
        )
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Knowledge source not found.")
    return {"source_id": str(row[0]), "rights_status": row[1]}


@router.post("/versions/{version_id}/pages/verify-all")
async def verify_all_knowledge_pages(version_id: UUID, payload: VerifyAllInput) -> dict:
    """Mark every page that has text as verified, using OCR/PDF text as final text.

    The admin confirms that they reviewed the OCR text. Pages without any text stay
    pending so they are never made searchable without content.
    """
    try:
        rows = await fetch_all(
            """
            UPDATE knowledge_pages
            SET final_text = COALESCE(
                    NULLIF(final_text, ''), NULLIF(ocr_text, ''), NULLIF(extracted_text, '')
                ),
                review_status = 'verified',
                reviewed_by = %s,
                reviewed_at = now(),
                updated_at = now()
            WHERE source_version_id = %s
              AND review_status <> 'verified'
              AND COALESCE(NULLIF(final_text, ''), NULLIF(ocr_text, ''), NULLIF(extracted_text, '')) IS NOT NULL
            RETURNING id
            """,
            (payload.reviewed_by, str(version_id)),
        )
    except psycopg.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge database is unavailable.") from exc
    return {"version_id": str(version_id), "verified": len(rows)}
