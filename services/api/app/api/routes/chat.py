import json
import logging
import re

import httpx
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.core.rag import retrieve_hybrid
from app.schemas.chat import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])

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

MODERN MEDICINE:
- Only when the student explicitly requests a modern/allopathic explanation, you may answer that portion using general medical knowledge. Clearly label it as modern medicine and do not attribute it to Siddha books.
- For comparisons, keep the Siddha portion limited to supplied passages and clearly separate the modern portion.

RESPONSE:
- Be direct, clear and educational.
- Distinguish source statements from interpretation.
- If evidence is insufficient, say so plainly.
- Return plain Markdown, not JSON.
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


def _explicitly_requests_modern_medicine(question: str) -> bool:
    pattern = r"\b(modern|allopathic|biomedical|western medicine)\b|நவீன மருத்துவம்|அலோபதி|ஆங்கில மருத்துவம்"
    return bool(re.search(pattern, question, flags=re.IGNORECASE))


@router.post("/chat", response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest) -> ChatResponse:
    # Search the current follow-up together with recent user questions so short
    # references (e.g. "what is the 5th item?") retrieve the same textbook topic.
    # Prior assistant answers are deliberately excluded from retrieval terms.
    prior_user_questions = [item.content for item in payload.history[-8:] if item.role == "user"][-3:]
    retrieval_query = " ".join(prior_user_questions + [payload.question])
    retrieval = await retrieve_hybrid(retrieval_query)
    rag_context, sources = retrieval.context, retrieval.sources

    # Fail closed: Siddha questions without book evidence never reach model memory.
    if not sources and not _explicitly_requests_modern_medicine(payload.question):
        if payload.language == "en":
            no_evidence = "This information was not found in the imported Siddha medical books. Please try a more specific term or consult the relevant textbook."
        else:
            no_evidence = "இந்தத் தகவல் பதிவேற்றப்பட்ட சித்த மருத்துவ நூல்களில் கிடைக்கவில்லை. நூலில் உள்ள குறிப்பிட்ட சொல்லைப் பயன்படுத்தி மீண்டும் கேட்கவும்."
        return ChatResponse(mode="siddha", answer=no_evidence, grounded=False, sources=[])

    chain = _get_agent_chain(payload)
    if not chain:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No AI provider is configured. Add GROQ_API_KEY, CLOUDFLARE_API_KEY, or GEMINI_API_KEY.",
        )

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
