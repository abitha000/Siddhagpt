import logging
from dataclasses import dataclass, field

from app.core.config import settings
from app.core.tanglish import QueryInterpretation, interpret_query
from app.db import fetch_all

logger = logging.getLogger(__name__)


@dataclass
class RetrievalResult:
    context: str
    sources: list[dict] = field(default_factory=list)
    interpretation: QueryInterpretation | None = None
    failure_stage: str | None = None


async def retrieve_hybrid(question: str, limit: int = 2) -> RetrievalResult:
    interp = await interpret_query(question)
    if not settings.database_url:
        return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="DATABASE_NOT_CONFIGURED")

    tokens = interp.search_tokens
    if not tokens:
        return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="TANGLISH_NORMALIZATION_FAILED")

    # Add 4-char Tamil root prefixes to handle Tamil sandhi/suffixes (e.g. கருப்பைக் -> கருப்)
    expanded_tokens = list(tokens)
    for t in tokens:
        if len(t) >= 5 and any("\u0B80" <= ch <= "\u0BFF" for ch in t):
            prefix = t[:4]
            if prefix not in expanded_tokens:
                expanded_tokens.append(prefix)
    tokens = expanded_tokens[:6]

    try:
        # Score pages by how many search tokens match in text or book title
        score_expr = " + ".join(
            ["(CASE WHEN COALESCE(kp.final_text, kp.extracted_text) ILIKE %s THEN 2 ELSE 0 END)" for _ in tokens]
        )
        where_expr = " OR ".join(
            ["COALESCE(kp.final_text, kp.extracted_text) ILIKE %s" for _ in tokens]
        )
        params = tuple([f"%{t}%" for t in tokens] + [f"%{t}%" for t in tokens])

        rows = await fetch_all(
            f"""
            SELECT ks.title,
                   kp.page_number,
                   LEFT(COALESCE(kp.final_text, kp.extracted_text), 500) AS snippet,
                   ({score_expr}) AS match_score
            FROM knowledge_pages kp
            JOIN knowledge_source_versions ksv ON ksv.id = kp.source_version_id
            JOIN knowledge_sources ks ON ks.id = ksv.source_id
            WHERE COALESCE(kp.final_text, kp.extracted_text, '') <> ''
              AND kp.review_status = 'verified'
              AND ks.rights_status IN ('public_domain', 'licensed', 'permission_granted')
              AND ({where_expr})
            ORDER BY match_score DESC, kp.page_number ASC
            LIMIT {limit}
            """,
            params,
        )
        if not rows:
            return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="RETRIEVAL_NO_MATCH")

        context_parts = []
        sources = []
        for title, page_num, snippet, score in rows:
            context_parts.append(f"[Book: {title}, Page {page_num}, Score {score}]\n{snippet}")
            sources.append({"title": title, "page": page_num})

        return RetrievalResult(
            context="\n\n---\n\n".join(context_parts),
            sources=sources,
            interpretation=interp,
            failure_stage=None,
        )
    except Exception as exc:
        logger.warning("Hybrid retrieval failed: %s", type(exc).__name__)
        return RetrievalResult(context="", sources=[], interpretation=interp, failure_stage="KEYWORD_SEARCH_FAILED")
