import hmac

from fastapi import Header, HTTPException, status

from app.core.config import settings


async def require_admin(x_admin_api_key: str | None = Header(default=None)) -> None:
    """Fail closed unless a server-side admin key is configured and supplied."""
    configured = settings.admin_api_key
    if not configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge administration is not configured.",
        )
    if not x_admin_api_key or not hmac.compare_digest(x_admin_api_key, configured):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid administrator credentials are required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
