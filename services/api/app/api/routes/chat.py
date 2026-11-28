import json

import httpx
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])

SYSTEM_PROMPT = """You are SiddhaGPT, an educational learning assistant for BSMS students.
Answer primarily in the language requested by the student. Tamil is the default.
Use precise Siddha Tamil terminology and include English medical terminology in parentheses
when it improves clarity.

AUTOMATIC PERSPECTIVE:
- Infer the perspective from the student's actual wording and the conversation context.
- If they explicitly ask for a modern, biomedical, contemporary, clinical, or modern medical
  perspective, answer from that perspective and set mode to "modern".
- If they ask for classical Siddha concepts, texts, principles, or Siddha explanation, set mode
  to "siddha".
- If they ask for comparison, correlation, both systems, or an integrated explanation, set mode
  to "integrated".
- If they do not specify, default to a Siddha educational explanation and add modern correlation
  only when it is useful and clearly distinguishable.
- Never ask the student to select a mode or use command syntax.

ACADEMIC INTEGRITY:
- Do not invent textbook references, authors, editions, page numbers, quotations, research papers,
  clinical trials, or source citations.
- No Siddha textbook retrieval corpus is connected yet. Do not claim that an answer is grounded
  in Siddha textbooks. If asked for a source-specific statement that you cannot verify, say so.
- Separate established information from interpretation and uncertainty.
- Do not present individualized diagnosis, prescriptions, or treatment instructions.
- This is educational support, not a substitute for a qualified clinician.

RESPONSE FORMAT:
Return only a valid JSON object with keys:
{"mode":"siddha|modern|integrated","answer":"complete student-facing answer","sources":[]}
The sources array must remain empty unless actual verified source records are provided in context.
Adapt depth to the question. If a student requests a 5-mark or 10-mark answer, structure it
accordingly. Use readable headings and numbered points where academically appropriate.
"""

def _build_messages(payload: ChatRequest) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in payload.history:
        messages.append({"role": item.role, "content": item.content})
    format_hint = {
        "auto": "Choose an appropriate answer structure based on the question.",
        "short": "Give a concise answer.",
        "5-mark": "Write an exam-ready 5-mark answer.",
        "10-mark": "Write a detailed, exam-ready 10-mark answer.",
        "research": "Use a research-oriented structure and clearly state evidence limitations.",
    }[payload.answer_format]
    language_hint = {
        "ta": "Respond in Tamil. Keep essential English medical terms in parentheses.",
        "en": "Respond in English.",
        "ta-en": "Respond in Tamil with relevant English medical terminology.",
    }[payload.language]
    messages.append({
        "role": "user",
        "content": f"{language_hint}\n{format_hint}\n\nStudent question:\n{payload.question}",
    })
    return messages


def _parse_model_content(content: str) -> tuple[str, str]:
    try:
        data = json.loads(content)
        mode = data.get("mode", "siddha")
        if mode not in {"siddha", "modern", "integrated"}:
            mode = "siddha"
        answer = data.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Model returned an empty answer.")
        return mode, answer.strip()
    except (json.JSONDecodeError, AttributeError, ValueError):
        # Keep a usable response if a compatible model ignores JSON mode.
        if not content.strip():
            raise ValueError("Model returned an empty response.")
        return "siddha", content.strip()


@router.post("/chat", response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest) -> ChatResponse:
    if settings.model_provider.lower() not in {"openai", "openai-compatible"}:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configure MODEL_PROVIDER=openai-compatible to enable AI answers.",
        )
    if not (settings.model_api_key and settings.model_name):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI provider is not configured. Add the server-side model key and model name.",
        )

    endpoint = settings.model_base_url.rstrip("/") + "/chat/completions"
    request_body = {
        "model": settings.model_name,
        "messages": _build_messages(payload),
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }

    try:
        async with httpx.AsyncClient(timeout=settings.model_timeout_seconds) as client:
            response = await client.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {settings.model_api_key}",
                    "Content-Type": "application/json",
                },
                json=request_body,
            )
            response.raise_for_status()
            provider_data = response.json()
            content = provider_data["choices"][0]["message"]["content"]
            mode, answer = _parse_model_content(content)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="The AI provider took too long to respond.") from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail="The AI provider rejected the request. Check the configured model and provider settings.",
        ) from exc
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned an invalid response. Check provider compatibility.",
        ) from exc

    return ChatResponse(answer=answer, mode=mode, grounded=False, sources=[])
