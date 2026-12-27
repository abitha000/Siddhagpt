import asyncio

import pytest

from app.api.routes.chat import _build_retrieval_query
from app.core import rag
from app.core.config import settings
from app.core.tanglish import QueryInterpretation
from app.schemas.chat import ChatResponse, HistoryMessage


@pytest.fixture
def captured_query(monkeypatch):
    captured: dict = {}

    async def fake_interpret(question: str) -> QueryInterpretation:
        return QueryInterpretation(
            original_query=question,
            language="ta",
            candidate_tamil_terms=["வர்மம்"],
            normalized_tamil="வர்மம்",
            search_tokens=["வர்மம்"],
            confidence=0.9,
        )

    async def fake_fetch_all(query: str, params: tuple = ()):
        captured["query"] = query
        captured["params"] = params
        return [("Varma Maruthuvam", 21, "வர்மம் புள்ளிகள்", 2)]

    monkeypatch.setattr(rag, "interpret_query", fake_interpret)
    monkeypatch.setattr(rag, "fetch_all", fake_fetch_all)
    monkeypatch.setattr(settings, "database_url", "postgresql://test")
    return captured


def test_retrieval_only_uses_verified_pages_with_eligible_rights(captured_query):
    result = asyncio.run(rag.retrieve_hybrid("வர்மம்"))

    query = captured_query["query"]
    assert "kp.review_status = 'verified'" in query
    assert (
        "ks.rights_status IN ('public_domain', 'licensed', 'permission_granted')"
        in query
    )
    assert result.failure_stage is None
    assert result.sources == [{"title": "Varma Maruthuvam", "page": 21}]


def test_english_question_expands_to_tamil_search_terms(monkeypatch):
    async def fake_fetch_all(query: str, params: tuple = ()):
        captured["params"] = params
        return [("Varma Maruthuvam", 21, "காய்ச்சல் இருமல்", 2)]

    captured: dict = {}
    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "database_url", "postgresql://test")
    monkeypatch.setattr(rag, "fetch_all", fake_fetch_all)

    result = asyncio.run(rag.retrieve_hybrid("Siddha treatment for fever and cough"))

    params = captured["params"]
    assert any("காய்ச்சல்" in p for p in params), params
    assert any("இருமல்" in p for p in params), params
    assert result.interpretation is not None
    assert "காய்ச்சல்" in result.interpretation.search_tokens
    assert result.sources == [{"title": "Varma Maruthuvam", "page": 21}]


def test_follow_up_question_retrieves_pages_from_previous_topic(monkeypatch):
    captured: dict = {}

    async def fake_fetch_all(query: str, params: tuple = ()):
        captured["query"] = query
        captured["params"] = params
        return [("Varma Maruthuvam", 21, "காய்ச்சல் இருமல் மருந்து அளவு", 2)]

    monkeypatch.setattr(settings, "groq_api_key", "")
    monkeypatch.setattr(settings, "database_url", "postgresql://test")
    monkeypatch.setattr(rag, "fetch_all", fake_fetch_all)

    history = [
        HistoryMessage(role="user", content="Siddha treatment for fever and cough"),
        HistoryMessage(role="assistant", content="Answer about fever and cough."),
    ]
    query = _build_retrieval_query("what is its dose?", history)
    result = asyncio.run(rag.retrieve_hybrid(query))

    assert "kp.review_status = 'verified'" in captured["query"]
    assert any("காய்ச்சல்" in p for p in captured["params"])
    assert any("இருமல்" in p for p in captured["params"])
    assert result.sources == [{"title": "Varma Maruthuvam", "page": 21}]


def test_grounded_response_from_retrieval_validates(captured_query):
    result = asyncio.run(rag.retrieve_hybrid("வர்மம்"))

    response = ChatResponse(
        answer="Grounded answer",
        grounded=bool(result.sources),
        sources=result.sources,
    )
    assert response.grounded is True
    assert response.sources == [{"title": "Varma Maruthuvam", "page": 21}]
