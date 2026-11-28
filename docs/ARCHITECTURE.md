# Technical architecture

## Initial stack
- Web: Next.js App Router, React, TypeScript, responsive CSS.
- API: FastAPI + Pydantic.
- Data: PostgreSQL with pgvector extension.
- Future model integration: provider adapter behind a stable internal interface; provider credentials stay server-side.
- Future retrieval: versioned source registry → page extraction/OCR → human review → structured passages → chunking → embeddings → vector + lexical retrieval.

## Request flow
1. Browser sends question, mode, language, answer format, and bounded conversation history to the Next.js route.
2. Next.js forwards the request to FastAPI.
3. FastAPI validates the contract and invokes orchestration (not yet implemented in this scaffold).
4. Orchestration will retrieve approved passages, generate an answer, and attach source metadata.
5. The UI will render the answer and its sources.

## Data principles
- Keep source metadata and passage provenance; retain page/edition identifiers.
- Store embedding model name and dimensions with each embedding version.
- Re-embedding must be versioned, not silently overwrite old vectors.
- Keep student conversation data private; define retention and deletion policies before launch.
- Do not store secrets in Git.

## Current implementation boundary
The UI and API contract are committed. The model adapter, database schema/migrations, auth, retrieval and streaming are future work. Until then the API intentionally responds with 503/501 rather than inventing a medical answer.
