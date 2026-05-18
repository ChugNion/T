# PROJECT_CONTEXT.md

# Trend Hunter Agent

AI-powered opportunity detection system that discovers rising trends, repeated pain points, unmet demands, and startup opportunities from online discussions.

Current MVP focuses on Reddit ingestion and building a scalable AI/data pipeline foundation.

---

# Core Vision

The long-term goal is to build an autonomous opportunity intelligence platform capable of:

1. Collecting internet discussions at scale
2. Detecting repeated pain points
3. Identifying emerging trends
4. Scoring business opportunities
5. Generating startup ideas automatically
6. Validating opportunities
7. Generating MVP/landing page assets
8. Creating a continuous AI + data feedback loop

---

# Current Architecture State

The system currently implements:

- FastAPI backend
- PostgreSQL + pgvector
- Redis infrastructure
- Transport abstraction layer
- Reddit ingestion pipeline
- Raw vs normalized content separation
- Repository pattern
- Transactional ingestion
- Idempotent upserts
- Alembic migrations
- Structured testing

Frontend exists as a minimal Next.js scaffold.

---

# Completed Milestones

## M1 — Backend Foundation

Implemented:
- FastAPI application setup
- Lifespan management
- PostgreSQL connection management
- Redis connection management
- Health/readiness endpoints
- Logging middleware
- Error handling
- Docker infrastructure
- Alembic setup
- Initial tests

---

## M2 — Domain Models & Persistence

Implemented:
- Source model
- ScrapeJob model
- Post model
- Comment model
- PainPoint model
- Opportunity model
- Repository layer
- CRUD patterns
- Alembic migrations
- Seeded reddit source
- Integration tests

---

## M3A — Reddit Transport + Normalization

Implemented:
- Transport abstraction
- JSON transport fallback
- PRAW-compatible architecture
- Raw Reddit DTOs
- Normalized DTOs
- Text normalization pipeline
- Engagement scoring
- Retry handling
- Reddit scraper layer

Key architectural decision:
Transport layer must remain replaceable without affecting normalization or persistence.

---

## M3B-0 — End-to-End Ingestion Validation

Implemented:
- Reddit ingestion orchestration
- ScrapeJob lifecycle handling
- Transaction-based ingestion
- Post/comment upserts
- Rollback safety
- Failure auditing
- End-to-end ingestion tests
- Debug logging

Current ingestion flow:

transport
→ normalize
→ repository upsert
→ transaction commit

---

# Current Repository Structure

## Backend

- `api/` → FastAPI routes
- `clients/` → transport/API clients
- `core/` → config, middleware, lifecycle, errors
- `db/` → sessions, Redis, base
- `models/` → SQLAlchemy ORM models
- `repositories/` → DB access layer
- `schemas/` → Pydantic DTOs
- `scrapers/` → normalization + scraping logic
- `services/` → orchestration/business logic
- `workers/` → future Celery tasks

---

# Key Architectural Decisions

## Raw vs Normalized Separation

Raw Reddit payloads are stored unchanged in JSONB.

Normalized fields are stored separately:
- normalized_text
- language
- engagement_score
- processed_at

This allows:
- replaying normalization later
- auditing ingestion
- future embedding regeneration
- preserving source fidelity

---

## Transport Abstraction

Transport is isolated from:
- normalization
- repositories
- ingestion logic

This allows:
- JSON scraping fallback
- OAuth migration later
- future multi-platform ingestion

---

## Idempotent Ingestion

Posts/comments are deduplicated using:
- `(source_id, external_id)`
- `(post_id, external_id)`

Re-ingestion updates rows safely.

---

# Current Constraints

- Reddit official OAuth access is restricted
- Current MVP primarily uses JSON transport
- Celery orchestration not implemented yet
- Embeddings not implemented yet
- Opportunity extraction not implemented yet
- Dashboard still minimal

---

# Immediate Next Priorities

Recommended next milestone:

## M3C — Internal Inspection APIs

Goals:
- inspect ingestion quality
- inspect stored data
- improve observability
- prepare dashboard foundation

Potential endpoints:
- /posts
- /comments
- /scrape-jobs
- /stats

---

# Future Planned Phases

## Phase 2
- embeddings
- clustering
- semantic search
- trend scoring
- virality estimation

## Phase 3
- opportunity generation
- AI summarization
- landing page generation
- waitlist generation

## Phase 4
- autonomous validation loops
- autonomous opportunity pipeline
- multi-source ingestion
- agent orchestration

---

# Development Principles

- MVP first
- modular architecture
- avoid premature optimization
- infrastructure simplicity initially
- strong separation of concerns
- scalable later
- observability before automation

---

# Important Notes for AI Agents

Before making changes:
1. inspect existing architecture
2. inspect repository patterns
3. inspect service layer conventions
4. preserve transport abstraction
5. preserve raw vs normalized separation
6. preserve idempotent ingestion behavior

Do NOT:
- tightly couple transport and persistence
- rewrite existing architecture unnecessarily
- bypass repositories
- mutate raw payloads
- introduce premature distributed complexity