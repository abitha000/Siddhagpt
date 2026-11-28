# SiddhaGPT — product scope

## Audience
BSMS students. The initial product is an educational companion, not a patient-facing diagnostic or prescribing service.

## Experience
- Conversation is the home screen; no subject catalogue or dashboard grid.
- Tamil is the default response language. Keep English medical terminology in parentheses where it improves precision.
- Modes: Siddha, Siddha + Modern, Modern.
- The assistant infers answer shape from the question (definition, short note, 5/10-mark answer, comparison, revision, research help). Students can explicitly request a format.
- Mobile-first layout, drawer navigation, single composer, and progressive discovery of capabilities.

## Answer quality contract
1. Separate classical Siddha descriptions from modern biomedical interpretation.
2. Cite identifiable source title/author/edition/page when available.
3. Distinguish textual claims, contemporary evidence, and model synthesis.
4. Mark uncertainty and conflicting interpretations.
5. Never invent references, page numbers, clinical findings, or quotations.
6. Avoid individualized diagnosis, prescriptions, or treatment instructions.

## Release milestones
- M0: repository scaffold and chat UI.
- M1: provider adapter, streaming, persistence, authentication.
- M2: source registry and ingestion/review pipeline for licensed Siddha texts.
- M3: retrieval, Tamil evaluation set, citations, answer-quality tests.
- M4: document/image upload and OCR review.
- M5: BSMS study workflows, MCQ and structured-answer modes.
- M6: subscriptions, usage limits, observability, privacy and security review.

## Out of scope for initial MVP
- Public diagnosis or treatment recommendations.
- Unverified scraped textbook corpus.
- Fake demo responses presented as grounded answers.
