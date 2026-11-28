import psycopg
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.admin_auth import require_admin

from app.db import fetch_one
from app.schemas.knowledge import SourceRegistration, SourceRegistrationResult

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
                payload.title,
                payload.source_type,
                payload.language_code,
                payload.author,
                payload.publisher,
                payload.edition,
                payload.publication_year,
                payload.isbn,
                payload.rights_status,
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
