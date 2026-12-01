import logging
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings

logger = logging.getLogger(__name__)


def b2_is_configured() -> bool:
    return bool(
        settings.b2_endpoint_url
        and settings.b2_bucket_name
        and settings.b2_key_id
        and settings.b2_application_key
    )


@lru_cache(maxsize=1)
def _get_s3_client():
    if not b2_is_configured():
        raise RuntimeError("Backblaze B2 storage is not configured.")

    kwargs = {
        "service_name": "s3",
        "endpoint_url": settings.b2_endpoint_url.rstrip("/"),
        "aws_access_key_id": settings.b2_key_id,
        "aws_secret_access_key": settings.b2_application_key,
        "config": Config(signature_version="s3v4"),
    }
    if settings.b2_region:
        kwargs["region_name"] = settings.b2_region

    return boto3.client(**kwargs)


def generate_download_url(object_key: str, expires_in: int = 3600) -> str:
    client = _get_s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.b2_bucket_name, "Key": object_key},
        ExpiresIn=expires_in,
    )


def generate_upload_url(
    object_key: str,
    content_type: str = "application/pdf",
    expires_in: int = 3600,
) -> str:
    client = _get_s3_client()
    return client.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.b2_bucket_name,
            "Key": object_key,
            "ContentType": content_type,
        },
        ExpiresIn=expires_in,
    )


def storage_is_ready() -> bool:
    if not b2_is_configured():
        return False
    try:
        client = _get_s3_client()
        client.head_bucket(Bucket=settings.b2_bucket_name)
        return True
    except (BotoCoreError, ClientError, RuntimeError) as exc:
        logger.error("Backblaze B2 readiness check failed: %s", type(exc).__name__)
        return False
