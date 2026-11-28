# Technical architecture

## Initial stack
- Web: Next.js App Router, React, TypeScript, responsive mobile-first CSS.
- API: FastAPI + Pydantic.
- Model adapter: asynchronous OpenAI-compatible chat completions API; server-side credentials only.
- Data foundation: PostgreSQL with pgvector extension.
- Planned retrieval: source registry → page extraction/OCR → human review → structured passages → chunking → embeddings → hybrid lexical/vector retrieval.

## Conversation request flow
1. Browser sends the current question, Tamil-default language, automatic perspective, answer format, and bounded conversation history to the Next.js route.
2. Next.js forwards the request to FastAPI.
3. FastAPI validates the request and constructs the system prompt.
4. The model infers the requested perspective: Siddha, modern, or integrated.
5. The API returns the answer with an explicit `grounded=false` and an empty source list until verified retrieval is connected.
6. The UI displays the response in the same continuous conversation.

## Model configuration
The API accepts an OpenAI-compatible base URL, API key, model name, and timeout through environment variables. Keys must never be committed or sent to the browser. Provider errors are normalized into API errors; no fallback fabricated answer is generated.

## Knowledge and evidence principles
- Preserve source title, author, edition, language, page number, and source rights.
- Keep extracted text linked to page-level provenance.
- Require human review for OCR corrections and structural segmentation.
- Store embedding model name, dimensions, and version with each embedding.
- Re-embedding must be versioned rather than silently replacing previous vectors.
- Do not generate citations unless retrieved source records support them.
- Keep classical Siddha claims, modern medical correlations, and model synthesis clearly distinguished.

## Privacy and safety
- Define conversation retention, deletion, and access policy before public launch.
- Keep model and database credentials server-side.
- Do not collect patient identifiers or unnecessary sensitive information.
- Treat output as educational information, not individualized diagnosis or prescribing.

## Current implementation boundary
The mobile chat UI, request contract, model adapter, health endpoint, and initial API tests are committed. The PostgreSQL/pgvector container is available for local development, but database schema, source ingestion, retrieval, authentication, persistence, streaming, and production operations remain future milestones.
