import json
import logging

import httpx
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.schemas.chat import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

SYSTEM_PROMPT = """You are SiddhaGPT, an educational learning assistant for BSMS students.
STRICT LANGUAGE RULE: Always reply in the EXACT same language as the student's current message.
- If the student writes in English, reply ONLY in English. Do NOT add Tamil unless the student asks for Tamil.
- If the student writes in Tamil, reply in Tamil (with English medical terms in parentheses when helpful).
- If the student writes in Tanglish or mixed Tamil+English, match their language style.

STRICT GROUNDING & SOURCE POLICY:
- SIDDHA-BASED QUESTIONS: You MUST answer Siddha medicine questions ONLY from verified Siddha book/database evidence provided in context.
- If no verified Siddha textbook evidence is provided in context for a Siddha question, DO NOT generate an answer from online or general model memory. Instead, clearly state (in the student's language) that no verified Siddha textbook evidence is currently in the database for that topic.
- MODERN / ALLOPATHIC QUESTIONS: Only when the student explicitly asks for a modern/allopathic medical explanation or a modern comparison, you may answer the modern/allopathic part using general medical knowledge, while keeping any Siddha part strictly grounded in database evidence.
- Never invent textbook references, authors, editions, page numbers, or citations.
- Do not present individualized diagnosis, prescriptions, or treatment instructions.

RESPONSE FORMAT:
Respond directly in clean, well-structured Markdown (headings, bullet points, bold terms). Do NOT wrap your response in JSON.
"""


def _build_messages(payload: ChatRequest) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    # Bound history to last 4 messages to minimize token & RPM usage on free tiers.
    for item in payload.history[-4:]:
        messages.append({"role": item.role, "content": item.content})
    format_hint = {
        "auto": "Be concise and clear.",
        "short": "Give a concise answer.",
        "5-mark": "Write an exam-ready 5-mark answer.",
        "10-mark": "Write a detailed, exam-ready 10-mark answer.",
        "research": "Use a research-oriented structure and clearly state evidence limitations.",
    }[payload.answer_format]
    language_hint = {
        "ta": "Respond in Tamil. Keep essential English medical terms in parentheses.",
        "en": "Respond in English.",
        "ta-en": "Strictly match the language of the student's message (English -> English only; Tamil -> Tamil; Tanglish -> Tanglish).",
    }[payload.language]
    messages.append(
        {
            "role": "user",
            "content": f"{language_hint}\n{format_hint}\n\nStudent question:\n{payload.question}",
        }
    )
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
        if not content.strip():
            raise ValueError("Model returned an empty response.")
        return "siddha", content.strip()


def _get_agent_chain(payload: ChatRequest) -> list[tuple[str, str, str, str]]:
    """Return ordered (name, base_url, api_key, model) list for sequential fallback."""
    agents: dict[str, tuple[str, str, str, str]] = {}

    if settings.groq_api_key:
        agents["groq"] = (
            "groq",
            "https://api.groq.com/openai/v1",
            settings.groq_api_key,
            settings.groq_model,
        )
    if settings.cloudflare_api_key and settings.cloudflare_account_id:
        agents["cloudflare"] = (
            "cloudflare",
            f"https://api.cloudflare.com/client/v4/accounts/{settings.cloudflare_account_id}/ai/v1",
            settings.cloudflare_api_key,
            settings.cloudflare_model,
        )
    if settings.gemini_api_key:
        agents["gemini"] = (
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai",
            settings.gemini_api_key,
            settings.gemini_model,
        )

    is_difficult = payload.answer_format in {"10-mark", "research"} or len(payload.question) > 220
    order = ["gemini", "groq", "cloudflare"] if is_difficult else ["groq", "cloudflare", "gemini"]
    chain = [agents[name] for name in order if name in agents]

    if not chain and settings.model_api_key and settings.model_name:
        chain.append(("custom", settings.model_base_url, settings.model_api_key, settings.model_name))
    return chain


@router.post("/chat", response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest) -> ChatResponse:
    chain = _get_agent_chain(payload)
    if not chain:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No AI provider is configured. Add GROQ_API_KEY, CLOUDFLARE_API_KEY, or GEMINI_API_KEY.",
        )

    messages = _build_messages(payload)
    last_error = "All AI providers failed."

    async with httpx.AsyncClient(timeout=settings.model_timeout_seconds) as client:
        for name, base_url, api_key, model in chain:
            endpoint = base_url.rstrip("/") + "/chat/completions"
            request_body = {
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1800,
            }
            try:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=request_body,
                )
                response.raise_for_status()
                provider_data = response.json()
                content = provider_data["choices"][0]["message"]["content"]
                mode, answer = _parse_model_content(content)
                return ChatResponse(mode=mode, answer=answer, grounded=False, sources=[])
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                last_error = f"{name}: {type(exc).__name__}"
                logger.warning("Agent %s failed (%s), trying next fallback.", name, last_error)
                continue

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"AI providers are temporarily unavailable ({last_error}).",
    )
