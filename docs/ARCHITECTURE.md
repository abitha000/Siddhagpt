# Technical architecture

## Ownership boundary
All project resources belong to the owner and must remain accessible from the owner's accounts. This includes GitHub, AI provider, database, object storage, hosting, domain/DNS, backups, monitoring, and billing. No resource may be created under an AI/developer-owned account or kept in a hidden workspace.

Before adopting an external service, document its purpose, owner account, data stored, permissions, limits/costs, export procedure, and deletion procedure. The owner must have administrator access, be able to export all data, rotate/revoke credentials, and terminate the service without developer intervention.

No hosted database has been provisioned. The Docker Compose PostgreSQL/pgvector service is optional local development only. A hosted database must be created in the owner's own account after the owner chooses/authorizes the provider. Schema and migrations will live in this repository; the owner can inspect and reproduce every database change.

## Initial stack
- Web: Next.js App Router, React, TypeScript, responsive mobile-first CSS.
- API: FastAPI + Pydantic.
- Model adapter: asynchronous OpenAI-compatible chat completions API; server-side credentials only.
- Initial model provider: Gemini Developer API through its OpenAI-compatible endpoint, using a model currently eligible for the account's free tier.
- Data foundation: PostgreSQL with pgvector extension; hosted instance owner-controlled, or local container for development.
- Planned retrieval: source registry → page extraction/OCR → human review → structured passages → chunking → embeddings → hybrid lexical/vector retrieval.

## Free-tier-first operating model
Use free plans and locally runnable components during development and a controlled pilot. Do not enable paid billing, paid hosting, paid API usage, or automatic overages without explicit owner approval. Free-tier quotas are ceilings, not availability guarantees.

- Check the current provider model list and quota in AI Studio; do not hard-code an assumption that every Gemini model is free.
- Gemini free-tier content may be used by Google to improve products. Do not transmit personal student data, patient-identifiable data, confidential uploads, or private conversations through that tier.
- Use public/licensed corpus material and synthetic test prompts for free-tier development.
- Keep the API key server-side, never in Next.js client code or Git.
- Add per-user/IP rate limits, bounded history, token caps, upload size caps, and quota monitoring.
- Batch OCR/embedding jobs, checkpoint progress, deduplicate, and support resumable ingestion.
- Monitor database size, file storage, egress, model calls, tokens, errors, and provider rate limits.
- Fail safely on quota exhaustion; do not silently route to a paid provider.

## Conversation request flow
1. Browser sends the current question, Tamil-default language, automatic perspective, answer format, and bounded conversation history to the Next.js route.
2. Next.js forwards the request to FastAPI.
3. FastAPI validates the request and constructs the system prompt.
4. The model infers the requested perspective: Siddha, modern, or integrated.
5. The API returns the answer with an explicit `grounded=false` and an empty source list until verified retrieval is connected.
6. The UI displays the response in the same continuous conversation.

## Model configuration
The API accepts an OpenAI-compatible base URL, API key, model name, and timeout through environment variables. Gemini's OpenAI-compatible endpoint can be configured without exposing credentials to the browser. Provider errors are normalized into API errors; no fallback fabricated answer is generated.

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
- Before production, review the model provider's current data-use terms and select a plan suitable for private user content.

## Current implementation boundary
The mobile chat UI, request contract, model adapter, health endpoint, and initial API tests are committed. The local database container is optional; no hosted database, storage bucket, or cloud resource has been created by the developer. Database schema, source ingestion, retrieval, authentication, persistence, streaming, and production operations remain future milestones.
