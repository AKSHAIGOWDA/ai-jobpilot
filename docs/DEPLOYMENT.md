# AI JobPilot — Deployment, Backup & Operations Guide

## 1. Local Self-Hosted Setup (Zero Investment)

1. Copy environment config and set strong secrets:
   ```bash
   cp .env.example .env
   ```
   Update `APP_SECRET_KEY`, `JWT_SECRET_KEY`, `ENCRYPTION_KEY`, `SUPER_ADMIN_EMAIL`, and `SUPER_ADMIN_PASSWORD`.

2. Start all services:
   ```bash
   docker compose up -d --build
   ```

3. Run migrations & seed (automatic on backend start, or manually):
   ```bash
   docker compose exec backend alembic upgrade head
   docker compose exec backend python -m app.scripts.seed
   ```

4. Access:
   - Frontend: http://localhost:3000
   - Backend API docs (dev): http://localhost:8000/api/docs

## 2. Optional Local AI with Ollama

To enable local LLM inference at zero cost:
1. Install Ollama on the host and pull a model:
   ```bash
   ollama pull llama3.2
   ```
2. Set in `.env`:
   ```env
   AI_PROVIDER=ollama
   OLLAMA_BASE_URL=http://host.docker.internal:11434
   OLLAMA_MODEL=llama3.2
   ```
3. Restart `backend` and `worker`:
   ```bash
   docker compose up -d backend worker
   ```
If Ollama is unavailable, AI JobPilot automatically falls back to `RuleBasedAIService`.

## 3. PostgreSQL Backup & Restore

### Backup
```bash
docker compose exec -T postgres pg_dump -U jobpilot jobpilot > jobpilot_backup_$(date +%F).sql
```

### Restore
```bash
cat jobpilot_backup_YYYY-MM-DD.sql | docker compose exec -T postgres psql -U jobpilot jobpilot
```

## 4. Running Tests
```bash
docker compose run --rm backend pytest -v
```
