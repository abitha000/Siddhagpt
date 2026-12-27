import pytest

from app.api.routes.chat import _build_messages, _parse_model_content
from app.schemas.chat import ChatRequest, ChatResponse


def test_chat_prompt_includes_automatic_perspective_and_question():
    payload = ChatRequest(
        question="Kunma Noi - explain from modern medical perspective",
        mode="auto",
        language="ta",
    )
    messages = _build_messages(payload)
    assert "AUTOMATIC PERSPECTIVE" in messages[0]["content"]
    assert "Kunma Noi - explain from modern medical perspective" in messages[-1]["content"]


def test_model_json_response_preserves_modern_intent():
    mode, answer = _parse_model_content(
        '{"mode":"modern","answer":"நவீன மருத்துவக் கண்ணோட்டம்","sources":[]}'
    )
    assert mode == "modern"
    assert answer == "நவீன மருத்துவக் கண்ணோட்டம்"


def test_model_response_does_not_invent_source_records():
    mode, answer = _parse_model_content(
        '{"mode":"integrated","answer":"ஒப்பீட்டு விளக்கம்","sources":[{"title":"fake"}]}'
    )
    assert mode == "integrated"
    assert answer == "ஒப்பீட்டு விளக்கம்"


def test_grounded_chat_response_accepts_integer_page():
    response = ChatResponse(
        answer="Grounded answer",
        grounded=True,
        sources=[{"title": "Varma Maruthuvam", "page": 21}],
    )
    assert response.grounded is True
    assert response.sources == [{"title": "Varma Maruthuvam", "page": 21}]


@pytest.mark.parametrize(
    "question,expected_mode",
    [
        ("Explain diabetes from modern medical perspective", "modern"),
        ("Compare siddha and modern view of Madhumegam", "integrated"),
        ("siddha vs modern medicine", "integrated"),
        ("வாதம் பித்தம் கபம் விளக்குக", "siddha"),
    ],
)
def test_plain_markdown_reply_infers_mode_from_question(question, expected_mode):
    mode, answer = _parse_model_content("## Answer\n\nPlain Markdown text.", question)
    assert mode == expected_mode
    assert answer == "## Answer\n\nPlain Markdown text."
