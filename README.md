# Trend Hunter Agent

AI-powered opportunity detection from online discussions. **MVP focuses on Reddit** → pain points → startup ideas → dashboard.

## Quick Start

### Prerequisites

- Docker Desktop
- Python 3.11+
- Node.js 20+ (frontend, later milestones)

### 1. Infrastructure

```bash
cp .env.example .env
docker compose up -d postgres redis
```

### 2. Backend (local Python)

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Or run API in Docker (all services):**

```bash
docker compose up -d
```

Verify:

| Endpoint | Purpose |
|----------|---------|
| http://localhost:8000/health | Liveness (process alive) |
| http://localhost:8000/api/v1/status | Readiness (Postgres + Redis) |
| http://localhost:8000/docs | OpenAPI UI |

```bash
cd backend && pytest tests/ -v
pytest tests/ -v -m integration   # when postgres+redis are up
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open: http://localhost:3000

## Project Layout

```
trend-hunter-agent/
├── backend/          # FastAPI + Celery
├── frontend/         # Next.js dashboard
├── docs/             # Architecture & design
├── docker-compose.yml
└── PROJECT_ROADMAP.md
```

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Roadmap](PROJECT_ROADMAP.md)

## Current Milestone

**M1 Backend Foundation complete** — Next: **M2 Database Schema & Domain Models**
