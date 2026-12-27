import asyncio

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.api.routes import chat
from app.api.routes.chat import _check_chat_rate_limit, create_chat_completion
from app.core.config import settings
from app.schemas.chat import ChatRequest


def _request(ip: str) -> Request:
    return Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/chat",
            "headers": [(b"x-forwarded-for", ip.encode())],
            "client": (ip, 1234),
        }
    )


@pytest.fixture(autouse=True)
def clean_buckets(monkeypatch):
    chat._chat_requests.clear()
    monkeypatch.setattr(settings, "chat_rate_limit_requests", 2)
    monkeypatch.setattr(settings, "chat_rate_limit_window_seconds", 60)
    yield
    chat._chat_requests.clear()


def test_chat_rate_limit_blocks_after_limit_for_same_ip():
    _check_chat_rate_limit("1.2.3.4")
    _check_chat_rate_limit("1.2.3.4")
    with pytest.raises(HTTPException) as exc:
        _check_chat_rate_limit("1.2.3.4")
    assert exc.value.status_code == 429
    assert int(exc.value.headers["Retry-After"]) >= 1


def test_chat_rate_limit_uses_last_forwarded_ip():
    assert chat._client_ip(_request("9.9.9.9, 1.2.3.4")) == "1.2.3.4"
    assert chat._client_ip(_request(" 1.2.3.4 , ")) == "1.2.3.4"


def test_chat_endpoint_returns_429_when_limited(monkeypatch):
    for key in ("groq_api_key", "cloudflare_api_key", "gemini_api_key", "model_api_key"):
        monkeypatch.setattr(settings, key, "")
    payload = ChatRequest(question="fever")

    # First two calls pass the rate check and fail later on missing provider config.
    for _ in range(2):
        with pytest.raises(HTTPException) as exc:
            asyncio.run(create_chat_completion(payload, _request("9.9.9.9")))
        assert exc.value.status_code == 503
    with pytest.raises(HTTPException) as exc:
        asyncio.run(create_chat_completion(payload, _request("9.9.9.9")))
    assert exc.value.status_code == 429
