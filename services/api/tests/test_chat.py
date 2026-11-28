from app.api.routes.chat import _build_messages, _parse_model_content
from app.schemas.chat import ChatRequest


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
