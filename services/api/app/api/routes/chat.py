import json
import logging

import httpx
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.core.rag import retrieve_hybrid
from app.schemas.chat import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

SYSTEM_PROMPT = """You are SiddhaGPT, an educational learning assistant for BSMS students.
STRICT LANGUAGE RULE: Always reply in the EXACT same language as the student's current message.
- If the student writes in English, reply ONLY in English. Do NOT add Tamil unless the student asks for Tamil.
- If the student writes in Tamil, reply in Tamil (with English medical terms in parentheses when helpful).
- If the student writes in Tanglish or mixed Tamil+English, match their language style.

AUTOMATIC PERSPECTIVE: Infer the requested perspective from the student's wording. For an explicitly modern/allopathic question, answer from the modern medical perspective; for a Siddha question, use verified Siddha textbook evidence; for an explicit comparison, provide an integrated comparison. Do not force a Siddha perspective when the student explicitly requests a modern medical explanation.\n\nSTRICT GROUNDING & SOURCE POLICY:
- SIDDHA-BASED QUESTIONS: You MUST answer Siddha medicine questions ONLY from verified Siddha book/database evidence provided in context.
- If no verified Siddha textbook evidence is provided in context for a Siddha question, DO NOT generate an answer from online or general model memory. Instead, clearly state (in the student's language) that no verified Siddha textbook evidence is currently in the database for that topic.
- MODERN / ALLOPATHIC QUESTIONS: Only when the student explicitly asks for a modern/allopathic medical explanation or a modern comparison, you may answer the modern/allopathic part using general medical knowledge, while keeping any Siddha part strictly grounded in database evidence.
- Never invent textbook references, authors, editions, page numbers, or citations.
- Do not present individualized diagnosis, prescriptions, or treatment instructions.

RESPONSE FORMAT:
Respond directly in clean, well-structured Markdown (headings, bullet points, bold terms). Do NOT wrap your response in JSON.
"""


STOP_WORDS = {
    "the", "and", "for", "from", "with", "about", "what", "how", "why", "who",
    "siddha", "book", "books", "explain", "tell", "give", "mark", "level",
    "பற்றி", "கூறுங்கள்", "விளக்குக", "என்ன", "எப்படி",
}


async def _expand_search_tokens(question: str) -> list[str]:
    """Extract search keywords, expanding English/Tanglish terms to Tamil for Siddha book lookup."""
    tokens = [
        t for t in re.findall(r"[\w\u0B80-\u0BFF]{3,}", question)
        if len(t) >= 3 and t.lower() not in STOP_WORDS
    ][:5]
    if not tokens:
        return []
    # If query has Latin characters (English/Tanglish), ask fast Groq model for Tamil equivalents
    if re.search(r"[A-Za-z]{3,}", question) and settings.groq_api_key:
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "openai/gpt-oss-20b",
                        "messages": [
                            {
                                "role": "user",
                                "content": (
                                    "Convert this Siddha/medical query into 3 to 5 single-word Tamil search keywords "
                                    "(comma-separated, no explanation): " + question
                                ),
                            }
                        ],
                        "temperature": 0.0,
                        "max_tokens": 60,
                    },
                )
                if resp.status_code == 200:
                    raw = resp.json()["choices"][0]["message"]["content"]
                    tamil_tokens = [
                        t.strip() for t in re.findall(r"[\u0B80-\u0BFF]{2,}", raw)
                    ][:5]
                    tokens = list(dict.fromkeys(tamil_tokens + tokens))[:6]
        except Exception:
            pass
    return tokens


async def _retrieve_siddha_context(question: str) -> tuple[str, list[dict]]:
    """Retrieve matching Siddha book pages from Seemi Cloud PostgreSQL."""
    if not settings.database_url:
        return "", []
    tokens = await _expand_search_tokens(question)
    if not tokens:
        return "", []
    try:
        conditions = " OR ".join(["COALESCE(kp.final_text, kp.extracted_text) ILIKE %s" for _ in tokens])
        params = tuple(f"%{t}%" for t in tokens)
        rows = await fetch_all(
            f"""
            SELECT ks.title, kp.page_number, LEFT(COALESCE(kp.final_text, kp.extracted_text), 900)
            FROM knowledge_pages kp
            JOIN knowledge_source_versions ksv ON ksv.id = kp.source_version_id
            JOIN knowledge_sources ks ON ks.id = ksv.source_id
            WHERE COALESCE(kp.final_text, kp.extracted_text) IS NOT NULL
              AND ({conditions})
            LIMIT 4
            """,
            params,
        )
        if not rows:
            return "", []
        context_parts = []
        sources = []
        for title, page_num, snippet in rows:
            context_parts.append(f"[Book: {title}, Page {page_num}]\n{snippet}")
            sources.append({"title": title, "page": page_num})
        return "\n\n---\n\n".join(context_parts), sources
    except Exception as exc:
        logger.warning("RAG retrieval skipped: %s", type(exc).__name__)
        return "", []


def _build_messages(payload: ChatRequest, rag_context: str = "") -> list[dict[str, str]]:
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
    ctx_block = f"\n\nVERIFIED SIDDHA BOOK CONTEXT:\n{rag_context}" if rag_context else "\n\nVERIFIED SIDDHA BOOK CONTEXT: None found."
    messages.append(
        {
            "role": "user",
            "content": f"{language_hint}\n{format_hint}{ctx_block}\n\nStudent question:\n{payload.question}",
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


@router.post("/chat", response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest) -> ChatResponse:
    chain = _get_agent_chain(payload)
    if not chain:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No AI provider is configured. Add GROQ_API_KEY, CLOUDFLARE_API_KEY, or GEMINI_API_KEY.",
        )

    retrieval = await retrieve_hybrid(payload.question)
    rag_context, sources = retrieval.context, retrieval.sources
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
                mode, answer = _parse_model_content(content)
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
