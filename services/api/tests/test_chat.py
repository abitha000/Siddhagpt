import pytest

from app.api.routes.chat import _build_messages, _build_retrieval_query, _parse_model_content
from app.schemas.chat import ChatRequest, ChatResponse, HistoryMessage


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


def test_follow_up_question_includes_previous_user_question():
    history = [
        HistoryMessage(role="user", content="Siddha treatment for fever and cough"),
        HistoryMessage(role="assistant", content="Answer about fever."),
    ]
    query = _build_retrieval_query("what is its dose?", history)
    assert query == "Siddha treatment for fever and cough what is its dose?"


def test_follow_up_question_skips_repeated_current_question_in_history():
    history = [
        HistoryMessage(role="user", content="Siddha treatment for fever and cough"),
        HistoryMessage(role="assistant", content="Answer about fever."),
        HistoryMessage(role="user", content="what is its dose?"),
    ]
    query = _build_retrieval_query("what is its dose?", history)
    assert query == "Siddha treatment for fever and cough what is its dose?"


def test_standalone_question_is_not_rewritten():
    history = [HistoryMessage(role="user", content="Siddha treatment for fever and cough")]
    question = "Explain varma naadi points in detail"
    assert _build_retrieval_query(question, history) == question
    assert _build_retrieval_query("what is its dose?", []) == "what is its dose?"


def test_short_standalone_question_is_not_rewritten():
    history = [HistoryMessage(role="user", content="Siddha treatment for fever and cough")]
    assert _build_retrieval_query("Varma naadi", history) == "Varma naadi"
    assert _build_retrieval_query("குண்ம நோய்", history) == "குண்ம நோய்"
    assert _build_retrieval_query("what about dose?", history) == (
        "Siddha treatment for fever and cough what about dose?"
    )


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
