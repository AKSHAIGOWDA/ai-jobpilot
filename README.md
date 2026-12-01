# AI JobPilot

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-14-000000?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Celery](https://img.shields.io/badge/Celery-37814A?style=flat-square&logo=celery&logoColor=white)](https://docs.celeryq.dev/)

A private, invitation-only, multi-user AI-powered job discovery, ATS ingestion, matching, and application management platform with a FastAPI backend, Celery background workers, Next.js web frontend, and optional Tauri desktop shell.

---

## Problem Statement

Job seekers tracking roles across multiple Applicant Tracking Systems (Greenhouse, Lever, Ashby, and regional portals) face fragmented listings, repetitive resume-to-JD matching, and manual application tracking. **AI JobPilot** centralizes multi-source job ingestion, automated matching/scoring, document generation, and interview/application tracking in a self-hostable stack.

---

## Architecture

```text
Next.js 14 Frontend (Port 3000) / Tauri Desktop
        │
        ▼  REST API (/api/v1/*)
FastAPI Backend (Port 8000) ──► PostgreSQL (SQLAlchemy 2 Async + Alembic)
        │
        ├──► Celery Worker + Beat ◄──► Redis (Broker & Schedule)
        │         └── ATS Adapters (Greenhouse, Lever, Ashby, Manual Import)
        │
        └──► AI Layer (Ollama local-first, optional OpenAI/Anthropic, RuleBasedAIService fallback)
```

---

## Key Features

- **Multi-Source Job Ingestion**: Pluggable adapter registry (`backend/app/adapters/`) supporting Greenhouse, Lever, Ashby, extended ATS, international/restricted portals, and manual import.
- **Automated Matching & Intelligence**: Job discovery, profile-to-job matching (`matching_service.py`), resume querying (`resume_query_service.py`), and an AI assistant router.
- **Application & Interview Lifecycle**: Track applications, interviews, documents, notifications, and analytics across dedicated v1 routers.
- **Provider-Independent AI**: Defaults to local `Ollama` (`llama3.2`), supports optional OpenAI/Anthropic keys, and falls back to `RuleBasedAIService` when no LLM is available.
- **Role-Based Access & Invitations**: Invitation-only onboarding, Super Admin seeding, and JWT authentication.

---

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2
- **Task Queue**: Celery, Redis, Celery Beat
- **Database**: PostgreSQL (production/Docker) / SQLite (local dev)
- **Frontend**: Next.js 14, React, TypeScript, Tailwind CSS, shadcn/ui, Lucide Icons
- **Desktop (Optional)**: Tauri (`desktop/src-tauri`)
- **Testing**: `pytest` (unit & integration suites in `backend/tests/`)

---

## Folder Structure

```text
ai-jobpilot/
├── backend/
│   ├── app/
│   │   ├── adapters/       # ATS & job portal adapters (greenhouse, lever, ashby, etc.)
│   │   ├── api/v1/routers/ # analytics, applications, assistant, auth, automation, jobs, matches, etc.
│   │   ├── core/           # Config, security, logging
│   │   ├── integrations/   # External service integrations
│   │   ├── models/         # SQLAlchemy ORM models
│   │   ├── repositories/   # Data access layer
│   │   ├── schemas/        # Pydantic v2 request/response schemas
│   │   ├── scripts/        # CLI utilities (e.g., seed.py)
│   │   ├── services/       # Business logic (matching, discovery, documents, verification)
│   │   └── workers/        # Celery app & scheduled tasks
│   ├── migrations/         # Alembic database migrations
│   └── tests/              # Integration & unit tests
├── frontend/               # Next.js 14 + TypeScript web application
├── desktop/                # Optional Tauri desktop wrapper
├── docker/                 # Container build configurations
├── docs/                   # Deployment, backup & operations guide
└── docker-compose.yml
```

---

## Quick Start (Docker Compose — Recommended)

1. Copy `.env.example` to `.env` and set strong secrets (`APP_SECRET_KEY`, `JWT_SECRET_KEY`, `ENCRYPTION_KEY`, `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_PASSWORD`):
   ```bash
   cp .env.example .env
   ```
2. Start all services (PostgreSQL, Redis, FastAPI Backend, Celery Worker, Celery Beat, Next.js Frontend):
   ```bash
   docker compose up --build
   ```
3. Bootstrap the first Super Admin account:
   ```bash
   docker compose exec backend python -m app.scripts.seed
   ```
4. Access:
   - **Frontend**: [http://localhost:3000](http://localhost:3000)
   - **Backend API Docs**: [http://localhost:8000/api/docs](http://localhost:8000/api/docs)

---

## Local Development (Without Docker)

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

---

## Testing

Run the backend test suite (inside Docker or local `.venv`):

```bash
docker compose run --rm backend pytest -v
```

---

## Limitations & Future Improvements

- External ATS portals with strict anti-bot protections require manual import or authenticated session cookies (`restricted_portals.py`).
- Add end-to-end Playwright tests for the Next.js frontend workflows and CI/CD GitHub Actions workflows.

For backup, restore, and Ollama setup details, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
