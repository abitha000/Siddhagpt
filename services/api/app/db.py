import logging

from psycopg import AsyncConnection

from app.core.config import settings

logger = logging.getLogger(__name__)


async def fetch_one(query: str, params: tuple = ()) -> tuple | None:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    async with await AsyncConnection.connect(settings.database_url, connect_timeout=8) as connection:
        async with connection.cursor() as cursor:
            await cursor.execute(query, params)
            return await cursor.fetchone()


async def fetch_all(query: str, params: tuple = ()) -> list[tuple]:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    async with await AsyncConnection.connect(settings.database_url, connect_timeout=8) as connection:
        async with connection.cursor() as cursor:
            await cursor.execute(query, params)
            return await cursor.fetchall()


async def database_is_ready() -> bool:
    try:
        row = await fetch_one("SELECT 1")
        return row == (1,)
    except Exception as exc:
        # Never log DATABASE_URL or credentials. SQLSTATE and exception class are safe diagnostics.
        logger.error(
            "Database readiness check failed: %s (SQLSTATE=%s)",
            type(exc).__name__,
            getattr(exc, "sqlstate", None),
        )
        return False
