# AI JobPilot

Private, invitation-only, multi-user AI-powered job discovery and application management platform.

## Quick Start (Docker Compose — Recommended)

1. Copy `.env.example` to `.env` and update secrets:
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
4. Open [http://localhost:3000](http://localhost:3000) and sign in with `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` from `.env`.

## Local Development (Without Docker)

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\Activate.ps1 on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Architecture
- **Frontend**: Next.js 14, React, TypeScript, Tailwind CSS, shadcn/ui, Lucide Icons, PWA-ready
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2
- **Database**: PostgreSQL (primary) / SQLite (local dev)
- **Background Jobs**: Celery + Redis + Celery Beat
- **AI Layer**: Provider-independent (`Ollama` local-first, optional OpenAI/Anthropic, rule-based fallback)
