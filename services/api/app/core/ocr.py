"""Automatic page OCR with Gemini vision for scanned PDF pages.

OCR output is never treated as final text: pages are saved as ``needs_review`` and
become searchable only after a human verifies or corrects the text.
"""
from __future__ import annotations

import base64
import io
import re

import httpx

from app.core.config import settings

OCR_PROMPT = (
    "You are an OCR engine. Transcribe ALL text on this scanned book page exactly as it appears, "
    "character for character. The text may be in Tamil, English, or both. Preserve line breaks, "
    "paragraph order, punctuation, numbers, headings and tables in reading order. Do NOT translate, "
    "summarize, correct spelling, add headings, add explanations or wrap the output in code fences. "
    "Output only the transcribed text. If the page has no text, output nothing."
)

_FENCE_PATTERN = re.compile(r"^```[a-zA-Z]*\s*\n?|\n?```$")


class OcrNotConfiguredError(RuntimeError):
    """Raised when no OCR provider key is configured."""


class OcrError(RuntimeError):
    """Raised when the OCR provider fails or returns an unusable response."""


def is_ocr_configured() -> bool:
    return bool(settings.gemini_api_key)


def ocr_model() -> str:
    return settings.ocr_gemini_model or settings.gemini_model


def render_pdf_page_png(pdf_bytes: bytes, page_index: int, scale: float = 2.0) -> bytes:
    """Render one PDF page to a PNG image for OCR."""
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(pdf_bytes)
    try:
        page = document[page_index]
        bitmap = page.render(scale=scale)
        image = bitmap.to_pil()
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", optimize=True)
        return buffer.getvalue()
    finally:
        document.close()


def _clean_ocr_text(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = _FENCE_PATTERN.sub("", cleaned).strip()
    return cleaned


async def ocr_png_with_gemini(png_bytes: bytes) -> str:
    """Transcribe one page image with the Gemini Developer API (x-goog-api-key)."""
    if not settings.gemini_api_key:
        raise OcrNotConfiguredError("GEMINI_API_KEY is not configured.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{ocr_model()}:generateContent"
    body = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": OCR_PROMPT},
                    {
                        "inline_data": {
                            "mime_type": "image/png",
                            "data": base64.b64encode(png_bytes).decode("ascii"),
                        }
                    },
                ],
            }
        ],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 8192},
    }
    try:
        async with httpx.AsyncClient(timeout=settings.ocr_timeout_seconds) as client:
            response = await client.post(
                url,
                headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
                json=body,
            )
    except httpx.HTTPError as exc:
        raise OcrError(f"OCR provider request failed: {type(exc).__name__}") from exc
    if response.status_code >= 400:
        raise OcrError(f"OCR provider error (HTTP {response.status_code})")
    try:
        data = response.json()
        candidates = data.get("candidates") or []
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(str(part.get("text", "")) for part in parts)
    except (ValueError, AttributeError, IndexError, TypeError) as exc:
        raise OcrError("OCR provider returned an unreadable response.") from exc
    return _clean_ocr_text(text)


async def ocr_page_with_gemini(pdf_bytes: bytes, page_index: int) -> str:
    """Render one page of the PDF and return its OCR text."""
    png_bytes = render_pdf_page_png(pdf_bytes, page_index, settings.ocr_render_scale)
    return await ocr_png_with_gemini(png_bytes)
