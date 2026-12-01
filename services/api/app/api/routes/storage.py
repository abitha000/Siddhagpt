from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.core.admin_auth import require_admin
from app.core.storage import b2_is_configured, generate_download_url, generate_upload_url

router = APIRouter(prefix="/storage", tags=["storage"])


class StorageObjectRequest(BaseModel):
    object_key: str = Field(..., min_length=1, max_length=1024)

    @field_validator("object_key")
    @classmethod
    def validate_object_key(cls, value: str) -> str:
        if value.startswith("/") or ".." in value or "\\" in value:
            raise ValueError("Invalid object_key.")
        return value


class StorageUploadRequest(StorageObjectRequest):
    content_type: str = Field(default="application/pdf", min_length=1, max_length=128)


class PresignedUrlResponse(BaseModel):
    url: str
    object_key: str
    expires_in: int = 3600


@router.post(
    "/download-url",
    response_model=PresignedUrlResponse,
    dependencies=[Depends(require_admin)],
)
async def create_download_url(payload: StorageObjectRequest) -> PresignedUrlResponse:
    if not b2_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backblaze B2 storage is not configured.",
        )
    try:
        url = generate_download_url(payload.object_key)
        return PresignedUrlResponse(url=url, object_key=payload.object_key)
    except (BotoCoreError, ClientError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Backblaze B2 storage is temporarily unavailable.",
        ) from exc


@router.post(
    "/upload-url",
    response_model=PresignedUrlResponse,
    dependencies=[Depends(require_admin)],
)
async def create_upload_url(payload: StorageUploadRequest) -> PresignedUrlResponse:
    if not b2_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backblaze B2 storage is not configured.",
        )
    try:
        url = generate_upload_url(payload.object_key, content_type=payload.content_type)
        return PresignedUrlResponse(url=url, object_key=payload.object_key)
    except (BotoCoreError, ClientError, RuntimeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Backblaze B2 storage is temporarily unavailable.",
        ) from exc
