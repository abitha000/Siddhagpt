import json
import logging
import re
import threading
import time
from collections import deque

import httpx
from fastapi import APIRouter, HTTPException, Request, status

from app.core.config import settings
from app.core.rag import retrieve_hybrid
from app.schemas.chat import ChatRequest, ChatResponse, HistoryMessage

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

_chat_requests: dict[str, deque[float]] = {}
_chat_requests_lock = threading.Lock()


def _client_ip(request: Request) -> str:
    # Use the last address: the nearest proxy appends the real client IP after
    # any values the client supplied, so earlier entries are not trustworthy.
    forwarded = [
        part.strip()
        for part in request.headers.get("x-forwarded-for", "").split(",")
        if part.strip()
    ]
    if forwarded:
        return forwarded[-1]
    return request.client.host if request.client else "unknown"


def _check_chat_rate_limit(ip: str) -> None:
    now = time.monotonic()
    window = settings.chat_rate_limit_window_seconds
    limit = settings.chat_rate_limit_requests
    with _chat_requests_lock:
        if len(_chat_requests) > 10_000:
            for key in [k for k, v in _chat_requests.items() if not v or now - v[-1] >= window]:
                del _chat_requests[key]
        bucket = _chat_requests.setdefault(ip, deque())
        while bucket and now - bucket[0] >= window:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(window - (now - bucket[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many chat requests. Please wait and try again.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)

SYSTEM_PROMPT = """You are SiddhaGPT, an educational learning assistant for BSMS students.
LANGUAGE: Reply in the same language as the student's current question. Tamil questions receive Tamil answers; English questions receive English answers; Tanglish questions receive Tanglish.

STRICT BOOK-GROUNDED SIDDHA POLICY:
- For Siddha questions, use ONLY the supplied Siddha book passages as factual evidence.
- Your pretrained knowledge, assumptions, internet knowledge and conversation history are NOT evidence.
- Do not add definitions, anatomy, classifications, causes, symptoms, treatments or explanations unless the supplied passages support them.
- Do not infer that a fact is in a book merely because it is medically plausible.
- If passages only partially answer the question, explain only the supported portion and state what is not established.
- Cite only exact book titles and page numbers shown in the supplied context. Never invent or alter citations.
- Treat previous conversation as conversational context only, never as evidence.
- Do not provide individualized diagnosis, prescriptions or treatment instructions.

AUTOMATIC PERSPECTIVE: Infer the requested perspective from the student's wording. For an explicitly modern/allopathic question, answer from the modern medical perspective; for a Siddha question, use verified Siddha textbook evidence; for an explicit comparison, provide an integrated comparison. Do not force a Siddha perspective when the student explicitly requests a modern medical explanation.

MODERN MEDICINE:
- Only when the student explicitly requests a modern/allopathic explanation, you may answer that portion using general medical knowledge. Clearly label it as modern medicine and do not attribute it to Siddha books.
- For comparisons, keep the Siddha portion limited to supplied passages and clearly separate the modern portion.

RESPONSE:
- Be direct, clear and educational.
- Distinguish source statements from interpretation.
- If evidence is insufficient, say so plainly.
- Return plain Markdown, not JSON.
"""


def _build_messages(payload: ChatRequest, rag_context: str = "") -> list[dict[str, str]]:
    # History resolves references only. It is not factual evidence; the freshly
    # retrieved book passages below remain the sole Siddha evidence.
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]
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
    history_block = ""
    if payload.history:
        history_block = "\n\nCONVERSATION HISTORY (reference resolution only; NOT factual evidence):\n" + "\n".join(
            f"{item.role.upper()}: {item.content}" for item in payload.history[-8:]
        )
    ctx_block = f"\n\nVERIFIED SIDDHA BOOK CONTEXT (the ONLY Siddha factual evidence):\n{rag_context}" if rag_context else "\n\nVERIFIED SIDDHA BOOK CONTEXT: None found."
    messages.append(
        {
            "role": "user",
            "content": f"{language_hint}\n{format_hint}{history_block}{ctx_block}\n\nCURRENT STUDENT QUESTION:\n{payload.question}",
        }
    )
    return messages


FOLLOW_UP_PATTERN = re.compile(
    r"\b(it|its|this|that|these|those|they|them|their|he|she|same|also|too)\b"
    r"|அது|அதன்|அதற்கு|இது|இதன்|இதற்கு|அவை|அவற்றின்|மேலும்",
    re.IGNORECASE,
)


FOLLOW_UP_START_PATTERN = re.compile(
    r"^(?:and|so|also|what about|how about|what of)\b", re.IGNORECASE
)


def _is_follow_up(question: str) -> bool:
    q = question.strip()
    return bool(FOLLOW_UP_PATTERN.search(q) or FOLLOW_UP_START_PATTERN.search(q))


def _build_retrieval_query(question: str, history: list[HistoryMessage]) -> str:
    """Add recent user questions to a follow-up so retrieval keeps the topic."""
    if not _is_follow_up(question):
        return question
    user_messages = [m.content.strip() for m in history if m.role == "user" and m.content.strip()]
    if not user_messages:
        return question
    context_parts: list[str] = []
    for text in reversed(user_messages):
        if text.lower() == question.strip().lower():
            continue
        context_parts.insert(0, text[:300])
        if not _is_follow_up(text) or len(context_parts) >= 2:
            break
    if not context_parts:
        return question
    return " ".join(context_parts + [question.strip()])


def _infer_mode_from_question(question: str) -> str:
    """Fallback perspective inference when the model returns plain Markdown."""
    q = question.lower()
    asks_modern = bool(re.search(r"\b(modern|allopathic|biomedical|western)\b|நவீன", q))
    asks_siddha = bool(re.search(r"\b(siddha|classical|traditional)\b|சித்த", q))
    asks_compare = bool(
        re.search(r"\b(compare|comparison|versus|vs)\b|ஒப்பீட|ஒப்பிட", q)
    )
    if asks_compare or (asks_modern and asks_siddha):
        return "integrated"
    if asks_modern:
        return "modern"
    return "siddha"


def _parse_model_content(content: str, question: str = "") -> tuple[str, str]:
    try:
        data = json.loads(content)
        mode = data.get("mode")
        if mode not in {"siddha", "modern", "integrated"}:
            mode = _infer_mode_from_question(question)
        answer = data.get("answer")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Model returned an empty answer.")
        return mode, answer.strip()
    except (json.JSONDecodeError, AttributeError, ValueError, TypeError):
        if not content.strip():
            raise ValueError("Model returned an empty response.")
        return _infer_mode_from_question(question), content.strip()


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
        agents["groq_fast"] = (
            "groq_fast",
            "https://api.groq.com/openai/v1",
            settings.groq_api_key,
            "openai/gpt-oss-20b",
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
    order = (
        ["gemini", "groq", "groq_fast", "cloudflare"]
        if is_difficult
        else ["groq", "groq_fast", "cloudflare", "gemini"]
    )
    chain = [agents[name] for name in order if name in agents]

    if not chain and settings.model_api_key and settings.model_name:
        chain.append(("custom", settings.model_base_url, settings.model_api_key, settings.model_name))
    return chain


async def _call_gemini_native(
    client: httpx.AsyncClient,
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
) -> str:
    """Call official Gemini Developer API using x-goog-api-key (supports AQ.-prefixed keys)."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    system_parts = [m["content"] for m in messages if m["role"] == "system"]
    contents = []
    if system_parts:
        contents.append({"role": "user", "parts": [{"text": "\n\n".join(system_parts)}]})
    for m in messages:
        if m["role"] != "system":
            contents.append(
                {
                    "role": "model" if m["role"] == "assistant" else "user",
                    "parts": [{"text": m["content"]}],
                }
            )
    body: dict = {
        "contents": contents,
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1800},
    }

    resp = await client.post(
        url,
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
        },
        json=body,
    )
    if resp.status_code in (401, 403):
        raise httpx.HTTPStatusError(
            f"Gemini authentication failed (HTTP {resp.status_code})",
            request=resp.request,
            response=resp,
        )
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _explicitly_requests_modern_medicine(question: str) -> bool:
    pattern = r"\b(modern|allopathic|biomedical|western medicine)\b|நவீன மருத்துவம்|அலோபதி|ஆங்கில மருத்துவம்"
    return bool(re.search(pattern, question, flags=re.IGNORECASE))


@router.post("/chat", response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest, request: Request) -> ChatResponse:
    _check_chat_rate_limit(_client_ip(request))
    chain = _get_agent_chain(payload)
    if not chain:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No AI provider is configured. Add GROQ_API_KEY, CLOUDFLARE_API_KEY, or GEMINI_API_KEY.",
        )

    # Search the current follow-up together with recent user questions so short
    # references (e.g. "what is the 5th item?") retrieve the same textbook topic.
    # Prior assistant answers are deliberately excluded from retrieval terms.
    retrieval = await retrieve_hybrid(_build_retrieval_query(payload.question, payload.history))
    rag_context, sources = retrieval.context, retrieval.sources

    # Fail closed: Siddha questions without book evidence never reach model memory.
    if not sources and not _explicitly_requests_modern_medicine(payload.question):
        if payload.language == "en":
            no_evidence = "This information was not found in the imported Siddha medical books. Please try a more specific term or consult the relevant textbook."
        else:
            no_evidence = "இந்தத் தகவல் பதிவேற்றப்பட்ட சித்த மருத்துவ நூல்களில் கிடைக்கவில்லை. நூலில் உள்ள குறிப்பிட்ட சொல்லைப் பயன்படுத்தி மீண்டும் கேட்கவும்."
        return ChatResponse(mode="siddha", answer=no_evidence, grounded=False, sources=[])

    messages = _build_messages(payload, rag_context=rag_context)
    provider_failures: list[str] = []
    # Use the configured provider timeout instead of the old hardcoded 8 seconds.
    # Keep a safe minimum so a misconfigured value cannot disable requests.
    provider_timeout = max(1.0, float(settings.model_timeout_seconds))

    async with httpx.AsyncClient(timeout=provider_timeout) as client:
        for name, base_url, api_key, model in chain:
            endpoint = base_url.rstrip("/") + "/chat/completions"
            request_body = {
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1800,
            }
            try:
                if name == "gemini":
                    content = await _call_gemini_native(client, api_key, model, messages)
                else:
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
                mode, answer = _parse_model_content(content, payload.question)
                return ChatResponse(
                    mode=mode,
                    answer=answer,
                    grounded=bool(sources),
                    sources=sources,
                )
            except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
                failure = f"{name}: {type(exc).__name__}"
                provider_failures.append(failure)
                logger.warning("Agent %s failed (%s), trying next fallback.", name, failure)
                continue

    failure_summary = "; ".join(provider_failures) or "No provider returned a response"
    logger.error("All configured AI providers failed: %s", failure_summary)
    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"AI providers are temporarily unavailable ({failure_summary}).",
    )
