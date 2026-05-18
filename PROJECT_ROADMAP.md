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

---

### ✅ M1 — Backend Foundation

**Goal:** Postgres, Redis, Alembic, logging, health checks.

---

### ✅ M2 — Database Schema & Domain Models

**Goal:** ORM models, repositories, domain tables, pgvector column.

---

### ✅ M3A — Reddit Client Foundation

**Goal:** Fetch + normalize Reddit data without persistence or workers.

**Deliverables:**
- [x] Model fields: `normalized_text`, `language`, `engagement_score` (posts), `processed_at`
- [x] Alembic `20260517_0003` — content normalization columns
- [x] `app/clients/reddit/` — transport abstraction (`json` + `praw` adapters)
- [x] `app/clients/reddit_client.py` — backward-compatible facade
- [x] `app/scrapers/normalize.py` — pure normalization functions
- [x] `app/scrapers/reddit.py` — `RedditScraper` orchestration
- [x] `app/schemas/reddit.py` — raw vs normalized DTOs
- [x] Reddit env config (`REDDIT_*` retries, intervals)
- [x] Unit tests: `test_reddit_normalize.py`, `test_reddit_client.py`

**How to verify:**
```bash
cd backend
alembic upgrade head
pytest tests/test_reddit_normalize.py tests/test_reddit_client.py -v
# Live API (requires credentials in .env):
# python -c "from app.scrapers.reddit import RedditScraper; print(len(RedditScraper().fetch_normalized_posts('SaaS', limit=3)))"
```

---

### ✅ M3B-0 — End-to-End Ingestion Validation

**Goal:** Validate transport → normalize → persist with idempotent upserts.

**Deliverables:**
- [x] `RedditIngestionService` — transactional ingest for one subreddit
- [x] Post/comment `upsert` by external id
- [x] `ScrapeJob` lifecycle: pending → running → done (failed job on rollback)
- [x] Preserves `raw` JSONB + updates `normalized_text` on re-scrape
- [x] Debug logging at INFO/DEBUG
- [x] E2E tests: `tests/test_ingestion_e2e.py` (mock transport + Postgres)

**How to verify:**
```bash
docker compose up -d postgres
cd backend && alembic upgrade head
pytest tests/test_ingestion_e2e.py -v
```

---

### ⬜ M3B-1 — Celery + Scrape API

**Goal:** Async orchestration and HTTP trigger.

**Tasks:**
- Celery task wrapping `RedditIngestionService`
- `POST /api/v1/scrape`
- Beat schedule for watch subreddits

**Exit criteria:** API trigger → background job → rows in `posts`.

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

- Embeddings on `normalized_text` (not raw JSONB)
- Trend / virality scoring
- Multi-source scrapers (HN, PH, X)

---

## Current Status

**Active milestone:** M3B-0 complete → **Next: M3B-1 (Celery + Scrape API)**

**Last updated:** 2026-05-17
