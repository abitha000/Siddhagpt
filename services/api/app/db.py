import asyncio
import logging
import re

import psycopg

from app.core.config import settings

logger = logging.getLogger(__name__)
_last_database_error = "not_checked"


def _safe_error(exc: Exception) -> str:
    message = str(exc)
    message = re.sub(r"(postgres(?:ql)?://[^:/@]+:)[^@]+(@)", r"\\1[REDACTED]\\2", message, flags=re.IGNORECASE)
    message = re.sub(r"(password[=: ]+)\\S+", r"\\1[REDACTED]", message, flags=re.IGNORECASE)
    message = re.sub(r"[\\r\\n]+", " ", message)
    return message[:240]


def _sync_fetch_one(query: str, params: tuple = ()) -> tuple | None:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    with psycopg.connect(settings.database_url, connect_timeout=8) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()


def _sync_fetch_all(query: str, params: tuple = ()) -> list[tuple]:
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")
    with psycopg.connect(settings.database_url, connect_timeout=8) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()


async def fetch_one(query: str, params: tuple = ()) -> tuple | None:
    return await asyncio.to_thread(_sync_fetch_one, query, params)


async def fetch_all(query: str, params: tuple = ()) -> list[tuple]:
    return await asyncio.to_thread(_sync_fetch_all, query, params)


async def database_is_ready() -> bool:
    global _last_database_error
    try:
        row = await fetch_one("SELECT 1")
        _last_database_error = "none" if row == (1,) else "unexpected_query_result"
        return row == (1,)
    except Exception as exc:
        sqlstate = getattr(exc, "sqlstate", None)
        _last_database_error = f"{type(exc).__name__};sqlstate={sqlstate or 'none'};{_safe_error(exc)}"
        logger.error("Database readiness check failed: %s", _last_database_error)
        print(f"Database readiness check failed: {_last_database_error}", flush=True)
        return False


def database_error_diagnostic() -> str:
    return _last_database_error
