import re
from dataclasses import dataclass, field

import httpx

from app.core.config import settings

STOP_WORDS = {
    "the", "and", "for", "from", "with", "about", "what", "how", "why", "who",
    "is", "are", "was", "were", "in", "on", "of", "to", "a", "an",
    "siddha", "book", "books", "explain", "tell", "give", "mark", "level",
    "aspect", "modern", "allopathic", "compare", "comparison",
    "பற்றி", "கூறுங்கள்", "விளக்குக", "என்ன", "எப்படி",
}

# Phonetic consonant/vowel equivalences for Romanized Tamil (Tanglish)
PHONETIC_RULES: list[tuple[str, str]] = [
    (r"ch", "s"),
    (r"dh", "th"),
    (r"bh", "b"),
    (r"kh", "k"),
    (r"ph", "p"),
    (r"zh", "l"),
    (r"oo", "u"),
    (r"ee", "i"),
    (r"aa", "a"),
]


@dataclass
class QueryInterpretation:
    original_query: str
    language: str  # "ta" | "en" | "tanglish" | "mixed"
    candidate_tamil_terms: list[str] = field(default_factory=list)
    normalized_tamil: str = ""
    search_tokens: list[str] = field(default_factory=list)
    confidence: float = 0.0
    ambiguous: bool = False


def detect_language(text: str) -> str:
    has_tamil = bool(re.search(r"[\u0B80-\u0BFF]", text))
    has_latin = bool(re.search(r"[A-Za-z]", text))
    if has_tamil and has_latin:
        return "mixed"
    if has_tamil:
        return "ta"
    # Heuristic: common Tanglish suffixes/patterns
    if re.search(r"(?:vu|thu|dhu|kai|pai|noi|vali|neer|soodu|katti|moolam|vatham|pitham|kapham|sithaivu)", text, re.I):
        return "tanglish"
    return "en"


# English/Tanglish student terms mapped to Tamil search terms for verified Tamil pages.
ENGLISH_TAMIL_GLOSSARY: dict[str, list[str]] = {
    "fever": ["காய்ச்சல்"],
    "cough": ["இருமல்"],
    "cold": ["சளி"],
    "diabetes": ["மதுமேகம்", "நீரிழிவு"],
    "piles": ["மூலம்"],
    "jaundice": ["காமாலை"],
    "asthma": ["ஈளை"],
    "diarrhea": ["வயிற்றுப்போக்கு"],
    "headache": ["தலைவலி"],
    "ulcer": ["புண்"],
    "cancer": ["புற்றுநோய்"],
    "poison": ["விஷம்"],
    "heart": ["இதயம்"],
    "liver": ["கல்லீரல்"],
    "kidney": ["சிறுநீரகம்"],
    "blood": ["இரத்தம்"],
    "bone": ["எலும்பு"],
    "nerve": ["நரம்பு"],
    "eye": ["கண்"],
    "ear": ["காது"],
    "pregnancy": ["கர்ப்பம்"],
    "snake bite": ["பாம்பு கடி"],
    "scorpion": ["தேள்"],
    "wound": ["காயம்"],
    "joint pain": ["மூட்டு வலி"],
    "joint": ["மூட்டு"],
    "pain": ["வலி"],
    "swelling": ["வீக்கம்"],
    "allergy": ["ஒவ்வாமை"],
    "skin disease": ["தோல் நோய்"],
    "varma": ["வர்மம்"],
    "moolam": ["மூலம்"],
    "vatham": ["வாதம்"],
    "pitham": ["பித்தம்"],
    "kapham": ["கபம்"],
}


def english_to_tamil_terms(question: str) -> list[str]:
    """Offline fallback: map known English/Tanglish terms to Tamil search terms."""
    low = question.lower()
    terms: list[str] = []
    for phrase, tamil_terms in ENGLISH_TAMIL_GLOSSARY.items():
        if re.search(rf"\b{re.escape(phrase)}\b", low):
            terms.extend(tamil_terms)
    return list(dict.fromkeys(terms))


def phonetic_variants(token: str) -> list[str]:
    low = token.lower()
    variants = {low}
    for pattern, repl in PHONETIC_RULES:
        variants.add(re.sub(pattern, repl, low))
    return list(variants)


async def interpret_query(question: str) -> QueryInterpretation:
    lang = detect_language(question)
    base_tokens = [
        t for t in re.findall(r"[\w\u0B80-\u0BFF]{3,}", question)
        if len(t) >= 3 and t.lower() not in STOP_WORDS
    ][:6]

    tamil_terms: list[str] = [t for t in base_tokens if re.search(r"[\u0B80-\u0BFF]", t)]
    expanded_latin: list[str] = []
    for t in base_tokens:
        if re.search(r"[A-Za-z]", t):
            expanded_latin.extend(phonetic_variants(t))

    confidence = 0.9 if lang == "ta" else 0.5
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
                                    "You are a Tamil Siddha medical NLP normalizer. "
                                    "Convert this query (which may be Tanglish, English, or mixed) into 3 to 5 "
                                    "accurate Tamil medical search keywords (comma-separated, Tamil script only, no explanation): "
                                    + question
                                ),
                            }
                        ],
                        "temperature": 0.0,
                        "max_tokens": 80,
                    },
                )
                if resp.status_code == 200:
                    raw = resp.json()["choices"][0]["message"]["content"]
                    ai_tamil = [t.strip() for t in re.findall(r"[\u0B80-\u0BFF]{2,}", raw)][:6]
                    tamil_terms = list(dict.fromkeys(ai_tamil + tamil_terms))
                    if ai_tamil:
                        confidence = 0.85
        except Exception:
            pass

    if any(re.search("[A-Za-z]", t) for t in base_tokens):
        glossary_terms = english_to_tamil_terms(question)
        if glossary_terms:
            tamil_terms = list(dict.fromkeys(tamil_terms + glossary_terms))
            confidence = max(confidence, 0.75)

    all_tokens = list(dict.fromkeys(tamil_terms + base_tokens + expanded_latin))[:10]
    return QueryInterpretation(
        original_query=question,
        language=lang,
        candidate_tamil_terms=tamil_terms,
        normalized_tamil=" ".join(tamil_terms),
        search_tokens=all_tokens,
        confidence=confidence,
        ambiguous=confidence < 0.4,
    )
