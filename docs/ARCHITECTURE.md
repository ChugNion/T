# Trend Hunter Agent — System Architecture (MVP)

## 1. Problem & MVP Scope

**Problem:** Founders waste weeks manually browsing forums for ideas.

**MVP solves:** Automatically ingest Reddit discussions → detect recurring pain points → generate ranked startup ideas → show on a dashboard.

**Out of scope for MVP:** Multi-platform scraping, landing pages, autonomous validation, embeddings clustering (designed for, not built yet).

---

## 2. High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           FRONTEND (Next.js)                            │
│  Dashboard │ Pain Points │ Ideas │ Scrape Jobs                          │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ REST / JSON
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      API LAYER (FastAPI)                                │
│  /api/v1/posts  /pain-points  /opportunities  /scrape/trigger           │
└───────────────┬─────────────────────────────┬───────────────────────────┘
                │                             │
                ▼                             ▼
┌───────────────────────────┐   ┌─────────────────────────────────────────┐
│   SERVICE LAYER           │   │   WORKER LAYER (Celery)                 │
│   - ScrapeOrchestrator    │   │   - scrape_subreddit_task               │
│   - PainPointExtractor    │   │   - extract_pain_points_task            │
│   - IdeaGenerator         │   │   - generate_opportunities_task         │
│   - TrendScorer (Ph2)     │   │   Beat schedule: hourly scrape          │
└───────────────┬───────────┘   └──────────────────┬──────────────────────┘
                │                                   │
                ▼                                   ▼
┌───────────────────────────┐   ┌─────────────────────────────────────────┐
│ PostgreSQL + pgvector     │   │ Redis (broker + result backend)         │
│ posts, comments,          │   │                                         │
│ pain_points, opportunities│   │                                         │
└───────────────────────────┘   └─────────────────────────────────────────┘
                ▲
                │ PRAW / HTTP
┌───────────────┴───────────┐
│   EXTERNAL: Reddit API    │
│   (Phase 2+: HN, PH, …)   │
└───────────────────────────┘
```

### Why this shape?

| Decision | Rationale | Alternative rejected |
|----------|-----------|----------------------|
| Monorepo | One team, shared types, single deploy story | Polyrepo — overhead too early |
| Celery workers | Scraping + LLM calls are slow; API stays responsive | Sync in API — timeouts, poor UX |
| Postgres + pgvector | One DB for relational + vectors later | Pinecone now — extra cost/complexity |
| Reddit first | Rich text, comments, free API tier | 5 sources at once — shallow data |

---

## 3. Services & Modules

### Backend (`backend/app/`)

| Module | Responsibility |
|--------|----------------|
| `api/v1/` | HTTP routes, request validation, auth (later) |
| `core/` | Settings, logging, security helpers |
| `db/` | SQLAlchemy engine, session, base model |
| `models/` | ORM entities (no business logic) |
| `schemas/` | Pydantic DTOs (API ↔ service boundary) |
| `repositories/` | CRUD / queries (DB access only) |
| `services/` | Business logic (no HTTP, no raw SQL in routes) |
| `clients/reddit/` | Transport abstraction (`json`, `praw`, future `oauth`) |
| `scrapers/` | Fetch orchestration + normalization (transport-agnostic) |
| `workers/` | Celery app + task definitions |
| `ai/` (M3+) | Prompts, OpenAI client wrappers |

### Frontend (`frontend/src/`)

| Area | Responsibility |
|------|----------------|
| `app/` | Next.js App Router pages |
| `components/` | UI primitives |
| `lib/api.ts` | Typed fetch client to FastAPI |

### Cross-cutting

- **Config:** `pydantic-settings` from `.env`
- **Ids:** UUID primary keys; external IDs (Reddit) unique per source
- **Timestamps:** `created_at`, `updated_at` on all entities

---

## 3b. Reddit Ingestion Transports

```
RedditTransport (interface)
    ├── JsonRedditTransport   — public .json via httpx (default, no OAuth)
    ├── PrawRedditTransport   — OAuth via PRAW SDK
    └── (future) OAuthRedditTransport — direct api.reddit.com HTTP

parsers.py → RedditRawSubmission / RedditRawComment
normalize.py → RedditNormalizedPost / RedditNormalizedComment
```

Select via `REDDIT_TRANSPORT=json|praw`. Raw payloads include `transport` + `api_payload` for audit.

---

## 4. Data Pipeline (MVP)

```
1. TRIGGER
   User/API/Celery Beat → enqueue scrape_subreddit(subreddit, limit)

2. INGEST
   PRAW → fetch submissions + top-level comments
   → normalize → upsert posts/comments (dedupe by reddit_id)

3. EXTRACT (batch, async)
   Select recent posts for subreddit (e.g. last 24h, min score)
   → chunk text → OpenAI structured output
   → pain_point records (label, description, evidence_post_ids)

4. AGGREGATE
   Merge similar pain points (MVP: exact/normalized label match)
   Phase 2: embedding cosine similarity + cluster id

5. GENERATE IDEAS
   Top pain points → OpenAI → opportunity rows
   (title, pitch, target_user, monetization_hint, score)

6. SERVE
   Dashboard polls GET /pain-points, GET /opportunities
```

---

## 5. Database Schema (M2 — implemented)

### Entity relationship

```
sources ──┬──< scrape_jobs
          └──< posts ──< comments

pain_points ──< opportunities
     │
     └── evidence_post_ids[]  → posts.id (logical, not FK)
```

### Tables

| Table | Purpose |
|-------|---------|
| `sources` | Platform registry (`reddit`, later `hackernews`) |
| `scrape_jobs` | One ingestion run (subreddit, status, counts) |
| `posts` | Normalized submissions; deduped by `(source_id, external_id)` |
| `comments` | Comments on a post; deduped by `(post_id, external_id)` |
| `pain_points` | Recurring problem themes + optional `embedding vector(384)` |
| `opportunities` | Startup ideas linked to a pain point |

All tables use **UUID PKs** and **`created_at` / `updated_at`** (see `app/models/mixins.py`).

### Key constraints

- `posts`: `UNIQUE(source_id, external_id)` — idempotent scrapes
- `comments`: `UNIQUE(post_id, external_id)` — idempotent comment ingest
- `scrape_jobs` → `sources` **CASCADE**; `posts` → `scrape_jobs` **SET NULL**
- `comments` → `posts` **CASCADE**; `opportunities` → `pain_points` **CASCADE**

### Indexes (query patterns)

| Index | Supports |
|-------|----------|
| `ix_posts_subreddit_scraped` | Recent posts per subreddit |
| `ix_posts_source_scraped` | Source-scoped feeds |
| `ix_scrape_jobs_status_created` | Job queue / monitoring |
| `ix_pain_points_subreddit_mentions` | Top pain points by subreddit |
| `ix_opportunities_overall_score` | Ranked idea leaderboard |

### Migrations

| Revision | Content |
|----------|---------|
| `20260517_0001` | `CREATE EXTENSION vector` |
| `20260517_0002` | All domain tables + seed `sources.name = 'reddit'` |

### Code layout

- **ORM:** `backend/app/models/*.py`
- **API DTOs:** `backend/app/schemas/*.py` (separate from ORM)
- **DB access:** `backend/app/repositories/*.py`

### Vector search (Phase 2 — column ready)

`pain_points.embedding` is `vector(384)` (nullable). When populated:

```sql
SELECT id, label, embedding <=> :query_embedding AS distance
FROM pain_points
WHERE embedding IS NOT NULL
ORDER BY distance
LIMIT 20;
```

Add HNSW index when row count > ~10k:

```sql
CREATE INDEX ON pain_points USING hnsw (embedding vector_cosine_ops);
```

---

## 6. API Design (MVP)

Base URL: `http://localhost:8000/api/v1`

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Liveness (root level `/health` in M0) |
| POST | `/scrape` | Body: `{ "subreddit": "SaaS", "limit": 50 }` → job id |
| GET | `/scrape/{job_id}` | Job status |
| GET | `/posts` | Query: `subreddit`, `limit`, `offset` |
| GET | `/pain-points` | Query: `subreddit`, `sort=mentions` |
| GET | `/pain-points/{id}` | Detail + linked posts |
| POST | `/pain-points/extract` | Trigger extraction for subreddit |
| GET | `/opportunities` | Query: `min_score`, `limit` |
| POST | `/opportunities/generate` | Body: `{ "pain_point_id": "..." }` |

**Response envelope (optional later):**
```json
{ "data": {}, "meta": { "total": 100 } }
```

---

## 7. Reddit Scraping (MVP Design)

### Flow

1. **Auth:** Reddit app (script type for personal use) → `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT`
2. **Client:** PRAW (`praw`) — rate-limited, stable
3. **Fetch:** `subreddit.hot(limit=N)` or `.new()` — configurable
4. **Normalize:** Map to internal `Post` / `Comment` schema; store `raw` JSONB for debugging
5. **Dedup:** `UNIQUE(source_id, external_id)` — upsert on conflict
6. **Schedule:** Celery Beat every 6h for watched subreddits list in env

### Subreddits (starter list)

`SaaS`, `Entrepreneur`, `startups`, `SideProject`, `smallbusiness`

### Rate limits

- Reddit: ~60 requests/minute — batch comment fetch carefully
- MVP: scrape posts only first; expand to comments in M2.1 if needed

### Legal / ToS

Use official API (PRAW), respect rate limits, don't store PII beyond public usernames.

---

## 8. Embeddings & Clustering (Phase 2 — Designed Now)

```
Post/Comment text
    → sentence-transformers (all-MiniLM-L6-v2, 384-dim)
    → store in pain_points.embedding / posts.embedding
    → pgvector: SELECT ... ORDER BY embedding <=> query_embedding LIMIT k
    → HDBSCAN or k-means on batch for trend clusters
    → trend_score = velocity(mention_count) * cluster_size * avg_post_score
```

**Why defer?** MVP proves value with LLM extraction + label dedup. Vectors add ops complexity before we have data volume.

---

## 9. Deployment Architecture

### Local (M0–M5)

```
docker compose up -d    # postgres, redis
uvicorn + celery worker + celery beat
npm run dev             # frontend :3000
```

### Production (recommended path)

| Component | Platform | Notes |
|-----------|----------|-------|
| API | Railway / Render | Dockerfile, auto HTTPS |
| Worker | Same provider, separate service | Same image, different CMD |
| Postgres | Railway Postgres / Supabase | Enable pgvector |
| Redis | Upstash / Railway Redis | |
| Frontend | Vercel | `NEXT_PUBLIC_API_URL` |

```
                    ┌─────────────┐
                    │   Vercel    │
                    │  Next.js    │
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
                    │  FastAPI    │
                    │  (Railway)  │
                    └──────┬──────┘
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │ Postgres │ │  Redis   │ │  Celery  │
        │ pgvector │ │          │ │  worker  │
        └──────────┘ └──────────┘ └──────────┘
```

**Cost MVP:** ~$20–40/mo (DB + API + Redis + OpenAI usage variable).

---

## 10. Security & Ops (MVP baseline)

- Secrets in env only, never committed
- CORS restricted to frontend origin in prod
- API keys for scrape trigger (Phase 2)
- Structured logging (JSON later)
- Sentry optional post-MVP

---

## 11. Scaling Path

| Stage | Bottleneck | Mitigation |
|-------|------------|------------|
| 10k posts | DB size | Partition by `scraped_at`, archive old raw JSONB |
| LLM cost | Extraction | Batch + cache; smaller model for classify |
| Scraping | Rate limits | Queue per subreddit; exponential backoff |
| Search | Pain point dedup | pgvector + HNSW index |
| Multi-tenant | Isolation | `workspace_id` column (not in MVP) |
