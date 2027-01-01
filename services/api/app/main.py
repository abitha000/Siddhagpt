from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes.chat import router as chat_router
from app.api.routes.knowledge import router as knowledge_router
from app.api.routes.knowledge_import import router as knowledge_import_router
from app.api.routes.knowledge_pages import router as knowledge_pages_router
from app.api.routes.knowledge_review import router as knowledge_review_router
from app.api.routes.storage import router as storage_router
from app.core.storage import b2_is_configured, storage_is_ready
from app.db import database_is_ready, database_error_diagnostic

app = FastAPI(
    title="SiddhaGPT API",
    version="0.2.0",
    description="Tamil-first educational chat API for Siddha medicine students.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

app.include_router(chat_router, prefix="/v1")
app.include_router(knowledge_router, prefix="/v1")
app.include_router(knowledge_import_router, prefix="/v1")
app.include_router(knowledge_pages_router, prefix="/v1")
app.include_router(knowledge_review_router, prefix="/v1")
app.include_router(storage_router, prefix="/v1")

app.include_router(chat_router, prefix="/api")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")
app.include_router(knowledge_import_router, prefix="/api/v1")
app.include_router(knowledge_pages_router, prefix="/api/v1")
app.include_router(knowledge_review_router, prefix="/api/v1")
app.include_router(storage_router, prefix="/api/v1")


@app.get("/health")
@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "siddhagpt-api"}


@app.get("/health/database")
@app.get("/api/health/database")
async def database_health() -> dict[str, str]:
    if not settings.database_url:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="DATABASE_URL is not configured.")
    if not await database_is_ready():
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail=f"Database connection failed: {database_error_diagnostic()}")
    return {"status": "ok", "database": "connected"}


@app.get("/health/storage")
@app.get("/api/health/storage")
async def storage_health() -> dict[str, str]:
    if not b2_is_configured():
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="Backblaze B2 storage is not configured.")
    if not storage_is_ready():
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="Backblaze B2 storage connection failed.")
    return {"status": "ok", "storage": "connected", "provider": "backblaze-b2"}
