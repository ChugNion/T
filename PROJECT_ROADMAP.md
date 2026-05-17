# Trend Hunter Agent — Project Roadmap

> Living document. Updated after each completed milestone.

## Vision

Autonomous AI + data loop that discovers rising trends, pain points, and startup opportunities from online discussions, then scores, validates, and eventually generates MVPs.

## Tech Stack (Locked for MVP)

| Layer | Choice | Why |
|-------|--------|-----|
| API | FastAPI | Async, OpenAPI, fast iteration |
| Workers | Celery + Redis | Proven async job queue |
| DB | PostgreSQL + pgvector | Relational + embeddings in one DB |
| AI | OpenAI + sentence-transformers (Phase 2) | Quality + local embeddings option |
| Frontend | Next.js + Tailwind | Dashboard + future landing pages |
| Infra | Docker Compose → Railway/Render | Low cost, easy deploy |

---

## Milestones

### ✅ M0 — Architecture & Project Scaffold

**Goal:** Repo structure, docs, Docker dev stack, skeleton API.

**Deliverables:** `docs/ARCHITECTURE.md`, monorepo layout, `docker-compose.yml`, FastAPI/Next shells.

---

### ✅ M1 — Backend Foundation

**Goal:** Production-ready API foundation with Postgres, Redis, Alembic, logging, health checks.

**Deliverables:**
- [x] Settings (`pydantic-settings`) with `.env` from `backend/` or repo root
- [x] Async SQLAlchemy engine + session DI (`app/db/session.py`)
- [x] Async Redis pool (`app/db/redis.py`)
- [x] SQLAlchemy `Base` + Alembic wired (`alembic/env.py`)
- [x] Initial migration: `pgvector` extension
- [x] Structured logging (JSON in prod, readable in dev)
- [x] Global exception handlers (consistent `{ error: { code, message } }`)
- [x] Lifespan: init/dispose DB + Redis on startup/shutdown
- [x] `GET /health`, `GET /api/v1/health` (liveness)
- [x] `GET /api/v1/status` (readiness — Postgres + Redis, 503 if degraded)
- [x] Docker Compose `api` service
- [x] Pytest suite (unit + optional integration marker)

**How to verify:**
```bash
docker compose up -d
cd backend && pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
curl http://localhost:8000/health
curl http://localhost:8000/api/v1/status
pytest tests/ -v
pytest tests/ -v -m integration   # all deps up
```

---

### ⬜ M2 — Database Schema & Domain Models

**Goal:** Persistent storage for Reddit posts, comments, pain points, ideas.

**Tasks:**
- SQLAlchemy models: `Source`, `Post`, `Comment`, `PainPoint`, `Opportunity`, `ScrapeJob`
- Alembic migration for all tables + indexes
- Repository/service layer stubs

**Exit criteria:** `alembic upgrade head` creates all tables; CRUD smoke test passes.

---

### ⬜ M3 — Reddit Scraper (PRAW)

**Goal:** Ingest posts + comments from target subreddits.

**Tasks:**
- Reddit API credentials via env
- `scrapers/reddit.py` — fetch hot/new/top by subreddit
- Celery task `scrape_subreddit`
- Dedup by Reddit ID
- Store raw JSON + normalized fields

**Exit criteria:** Manual trigger scrapes r/SaaS; rows in `posts` / `comments`.

---

### ⬜ M4 — Pain Point Detection (LLM)

**Goal:** Extract repeated problems from batches of posts.

---

### ⬜ M5 — Opportunity & Idea Generation

**Goal:** Turn pain points into scored startup ideas.

---

### ⬜ M6 — Dashboard (Frontend)

**Goal:** Simple UI to browse trends, pain points, ideas.

---

### 🔮 Phase 2 (Post-MVP)

- Embeddings + pgvector clustering
- Trend / virality scoring
- Multi-source scrapers (HN, PH, X)

---

## Current Status

**Active milestone:** M1 complete → **Next: M2 (Database Schema & Domain Models)**

**Last updated:** 2026-05-17
