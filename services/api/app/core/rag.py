import logging
from dataclasses import dataclass, field

from app.core.config import settings
from app.core.tanglish import QueryInterpretation, interpret_query
from app.db import fetch_all

logger = logging.getLogger(__name__)

# Retrieval is deliberately page-based until chunk/embedding ingestion is implemented.
# Never treat a keyword hit as proof that every generated claim is supported.


@dataclass
class RetrievalResult:
    context: str
    sources: list[dict] = field(default_factory=list)
    interpretation: QueryInterpretation | None = None
    failure_stage: str | None = None


async def retrieve_hybrid(question: str, limit: int = 4) -> RetrievalResult:
    interp = await interpret_query(question)
    if not settings.database_url:
        return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="DATABASE_NOT_CONFIGURED")

    tokens = [token.strip() for token in interp.search_tokens if len(token.strip()) >= 2]
    if not tokens:
        return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="QUERY_HAS_NO_SEARCH_TERMS")

    # Add Tamil prefixes to tolerate common case suffixes. Keep exact terms first.
    expanded_tokens = list(tokens)
    for token in tokens:
        if len(token) >= 5 and any("\u0B80" <= char <= "\u0BFF" for char in token):
            prefix = token[:4]
            if prefix not in expanded_tokens:
                expanded_tokens.append(prefix)
    tokens = expanded_tokens[:8]

    try:
        score_expr = " + ".join(
            ["(CASE WHEN COALESCE(kp.final_text, kp.extracted_text, kp.ocr_text) ILIKE %s THEN 1 ELSE 0 END)" for _ in tokens]
        )
        where_expr = " OR ".join(
            ["COALESCE(kp.final_text, kp.extracted_text, kp.ocr_text) ILIKE %s" for _ in tokens]
        )
        patterns = [f"%{token}%" for token in tokens]
        rows = await fetch_all(
            f"""
            SELECT ks.title,
                   kp.page_number,
                   LEFT(COALESCE(kp.final_text, kp.extracted_text, kp.ocr_text), 1800) AS snippet,
                   ({score_expr}) AS match_score
            FROM knowledge_pages kp
            JOIN knowledge_source_versions ksv ON ksv.id = kp.source_version_id
            JOIN knowledge_sources ks ON ks.id = ksv.source_id
            WHERE COALESCE(kp.final_text, kp.extracted_text, kp.ocr_text, '') <> ''
              AND kp.review_status = 'verified'
              AND ks.rights_status IN ('public_domain', 'licensed', 'permission_granted')
              AND ({where_expr})
            ORDER BY match_score DESC, kp.page_number ASC
            LIMIT {max(1, min(limit, 6))}
            """,
            tuple(patterns + patterns),
        )
        if not rows:
            return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="RETRIEVAL_NO_MATCH")

        # Discard zero-score rows defensively; SQL currently filters them too.
        relevant_rows = [row for row in rows if row[3] and str(row[2] or "").strip()]
        if not relevant_rows:
            return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="RETRIEVAL_NO_RELEVANT_TEXT")

        context_parts = []
        sources = []
        seen = set()
        for title, page_num, snippet, score in relevant_rows:
            key = (title, page_num)
            if key in seen:
                continue
            seen.add(key)
            context_parts.append(
                f"[SOURCE: {title} | PAGE: {page_num} | QUERY TERM MATCHES: {score}]\n{snippet}"
            )
            sources.append({"title": title, "page": page_num})

        return RetrievalResult(
            context="\n\n---\n\n".join(context_parts),
            sources=sources,
            interpretation=interp,
            failure_stage=None,
        )
    except Exception as exc:
        logger.warning("Book retrieval failed: %s", type(exc).__name__)
        return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="BOOK_SEARCH_FAILED")
