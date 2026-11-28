# SiddhaGPT

A mobile-first, Tamil-first conversational learning assistant for BSMS students. Students ask naturally; SiddhaGPT infers whether they want a classical Siddha explanation, a modern medical perspective, or an integrated comparison. There are no visible subject categories or mode selectors.

## Ownership and access policy

**The owner controls every project resource.** GitHub repository, cloud accounts, API keys, database, storage, domain, deployments, billing, backups, and source corpus must be created inside accounts owned by the project owner. The developer/AI does not create or retain a separate private database, cloud account, API key, storage bucket, or hidden service for this project.

- The owner has administrator access and can independently sign in, inspect, export, back up, rotate credentials, change plans, and delete every resource.
- No production resource is provisioned in an AI/developer-owned account.
- No hidden database or undocumented third-party service is allowed.
- Any external service must be documented with purpose, owner account, data stored, access method, cost/limits, export path, and deletion procedure.
- The owner approves creation of each external cloud resource and any paid billing. Free-tier usage is the default.
- Local development containers are optional and run on the owner's own machine; they are not a hosted database or a production dependency.
- If the owner cannot access or export a resource directly, it must not become a production dependency.

## Product principles

- **Conversation first:** a clean phone-first chat interface, not a subject dashboard.
- **Automatic perspective:** infer intent from the question and conversation context.
- **Tamil by default:** use precise Tamil explanations and English medical terms in parentheses when useful.
- **Evidence-aware:** never invent textbook references, page numbers, research papers, or citations.
- **Student-focused:** support conceptual learning, revision, exam answers, and research literacy.
- **Safety-conscious:** educational support, not individualized diagnosis or prescribing.

## Free-tier-first development policy

Build and validate the complete MVP using free tiers wherever technically and legally practical. Do not enable paid billing, paid hosting, paid model usage, or automatic overages without the owner's explicit approval. Add usage limits, rate limits, request/token caps, storage quotas, and clear error handling from the beginning.

Free tiers are for development, corpus processing experiments, and a controlled pilot—not a promise of unlimited or production-grade availability. Upgrade only when real usage, reliability, privacy, or capacity requires it.

**Gemini free-tier data warning:** Google states that free-tier Gemini API content may be used to improve its products. Do not send student personal data, patient-identifiable information, confidential documents, or private conversations to a free-tier model. Use public/licensed learning material and synthetic test prompts only. Reassess data terms before public production.

## Repository structure

- `apps/web` — Next.js mobile-first chat UI and API proxy
- `services/api` — FastAPI API and configurable OpenAI-compatible model adapter
- `infra` — optional local PostgreSQL + pgvector development setup
- `docs` — product scope and technical architecture

## Requirements

- Node.js 20+
- Python 3.11+
- Docker Compose only if choosing local PostgreSQL development

## Run the web app

```bash
cd apps/web
cp .env.example .env.local
npm install
npm run dev
```

## Run the API

```bash
cd services/api
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

## Gemini free-tier configuration

Create a key in [Google AI Studio](https://aistudio.google.com/api-keys). Keep it in the API server environment only.

```dotenv
MODEL_PROVIDER=openai-compatible
MODEL_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
MODEL_API_KEY=your_gemini_api_key
MODEL_NAME=select-a-model-currently-eligible-for-your-free-tier
MODEL_TIMEOUT_SECONDS=60
```

Check current model availability and quotas in Google AI Studio before selecting `MODEL_NAME`; free-tier model access and rate limits can change. Never commit the key or expose it in browser code.

## Database ownership

The owner-controlled Supabase project is provisioned in the owner's Iyal organization (Mumbai region). The checked-in Docker Compose file remains an optional local development environment. The owner retains project ownership and can inspect, export, back up, rotate credentials, and revoke access at any time. The database schema and migrations are committed to this repository. The API connects using a server-side DATABASE_URL; never expose the database password or service-role key in browser code.

## Cost-control rules

- Keep paid provider billing disabled during the free-tier phase.
- Enforce per-user and per-IP request limits and bounded conversation history.
- Limit input/output tokens and reject oversized uploads.
- Process corpus embeddings in small batches with resumable jobs.
- Deduplicate source files and embeddings; do not re-embed unchanged pages.
- Cache deterministic retrieval results where safe.
- Track API calls, tokens, errors, database size, file storage, and egress.
- Stop or throttle workloads before provider or hosting quotas are exhausted.
- Never make a silent paid-tier switch or enable overages.

## Current implementation boundary

Implemented: mobile-first conversation UI, automatic-perspective request contract, configurable OpenAI-compatible chat adapter, health endpoint, initial API tests, CI workflow, owner-controlled Supabase corpus schema, page-level OCR/review APIs, and fail-closed admin authentication for corpus operations.

Not yet implemented: verified Siddha corpus ingestion into Supabase, retrieval and source citations, student authentication, persistent chat history, voice, file upload, subscription billing, production deployment, and end-to-end browser testing. OCR extraction of the uploaded 222-page Varmam PDF exists as a local review package; its pages are not yet imported or human-verified.

Until a licensed/verified knowledge corpus is ingested and retrieval is connected, model answers are **not textbook-grounded** and the API returns an empty sources list. Do not present them as verified Siddha textbook answers.
