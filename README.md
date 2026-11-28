# SiddhaGPT

A Tamil-first conversational knowledge assistant designed for BSMS students. The product is intentionally chat-first: students ask naturally, and the system routes questions to the appropriate Siddha knowledge, modern correlation, or research workflow behind the scenes.

## Product principles

- **Tamil first, terminology precise:** Tamil explanations with English medical terminology in parentheses where useful.
- **Conversation, not a dashboard:** a minimal ChatGPT-style interface; capabilities are discovered through questions.
- **Evidence-aware:** distinguish classical Siddha references, modern clinical evidence, and interpretation. Never invent citations.
- **Student-focused:** educational support for BSMS learning, revision, structured answers, and research literacy.
- **Safety-conscious:** educational information, not a substitute for diagnosis or individualized treatment.

## Repository structure

- `apps/web` — mobile-first Next.js chat interface and API proxy
- `services/api` — FastAPI backend and typed chat contract
- `infra` — local PostgreSQL + pgvector development services

## Quick start

### Requirements
- Node.js 20+
- Python 3.11+
- Docker Compose (for PostgreSQL)

### Web
```bash
cd apps/web
cp .env.example .env.local
npm install
npm run dev
```

### API
```bash
cd services/api
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Database
```bash
docker compose -f infra/docker-compose.yml up -d
```

The first slice provides the chat experience and API contract. A model provider and verified Siddha corpus must be configured before the assistant can generate grounded answers. The API returns an explicit `503` until that provider integration is enabled; it does not return fabricated sample medical answers.

## Environment

See `apps/web/.env.example` and `services/api/.env.example`. Never commit API keys or patient/student personal data.

## Current status

**Foundation / MVP scaffold.** Authentication, persistence, model orchestration, retrieval, citations, subscription billing, and admin tooling are planned follow-on milestones and are not represented as complete.
