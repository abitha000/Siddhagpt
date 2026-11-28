# SiddhaGPT

A mobile-first, Tamil-first conversational learning assistant for BSMS students. Students ask naturally; SiddhaGPT infers whether they want a classical Siddha explanation, a modern medical perspective, or an integrated comparison. There are no visible subject categories or mode selectors.

## Product principles

- **Conversation first:** a clean phone-first chat interface, not a subject dashboard.
- **Automatic perspective:** infer intent from the question and conversation context.
- **Tamil by default:** use precise Tamil explanations and English medical terms in parentheses when useful.
- **Evidence-aware:** never invent textbook references, page numbers, research papers, or citations.
- **Student-focused:** support conceptual learning, revision, exam answers, and research literacy.
- **Safety-conscious:** educational support, not individualized diagnosis or prescribing.

## Repository structure

- `apps/web` — Next.js mobile-first chat UI and API proxy
- `services/api` — FastAPI API and configurable OpenAI-compatible model adapter
- `infra` — local PostgreSQL + pgvector development services
- `docs` — product scope and technical architecture

## Requirements

- Node.js 20+
- Python 3.11+
- Docker Compose (for PostgreSQL)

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

Configure these values in `services/api/.env` to enable model responses:

```dotenv
MODEL_PROVIDER=openai-compatible
MODEL_BASE_URL=https://api.openai.com/v1
MODEL_API_KEY=your_server_side_api_key
MODEL_NAME=your_chat_model
MODEL_TIMEOUT_SECONDS=60
```

The adapter uses an OpenAI-compatible `/chat/completions` endpoint. Compatible providers can be used by changing `MODEL_BASE_URL`, `MODEL_NAME`, and the key. Keep credentials only in the API environment; never expose them in browser code or commit them.

## Run PostgreSQL + pgvector

From the repository root:

```bash
docker compose -f infra/docker-compose.yml up -d
```

The database container is a development dependency at this stage. The current chat endpoint does not yet retrieve Siddha textbook passages from it.

## Run API tests

```bash
cd services/api
pytest
```

## Current implementation boundary

Implemented: mobile-first conversation UI, automatic-perspective request contract, configurable OpenAI-compatible chat adapter, health endpoint, and initial API tests.

Not yet implemented: verified Siddha corpus ingestion, OCR/review pipeline, retrieval and source citations, persistent chat history, authentication, voice, file upload, subscription billing, production deployment, and end-to-end browser testing.

Until a licensed/verified knowledge corpus is ingested and retrieval is connected, model answers are **not textbook-grounded** and the API returns an empty sources list. Do not present them as verified Siddha textbook answers.
