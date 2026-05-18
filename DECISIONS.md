# DECISIONS.md

# Architecture Decision Log

This document tracks major architectural and engineering decisions made during development.

---

# ADR-001 — Use FastAPI for Backend

## Status
Accepted

## Context

The project requires:
- async-friendly APIs
- rapid MVP iteration
- clean OpenAPI support
- Python AI ecosystem compatibility
- easy service decomposition later

## Decision

Use FastAPI as the backend framework.

## Consequences

Pros:
- excellent developer velocity
- async support
- automatic OpenAPI docs
- strong typing support
- modern Python ecosystem

Cons:
- async complexity
- SQLAlchemy async caveats
- dependency injection learning curve

---

# ADR-002 — PostgreSQL + pgvector

## Status
Accepted

## Context

Future roadmap requires:
- embeddings
- semantic search
- clustering
- vector similarity queries

## Decision

Use PostgreSQL with pgvector extension.

## Consequences

Pros:
- relational + vector support in one DB
- simpler MVP infra
- easier migrations
- transactional consistency

Cons:
- vector scaling limits at very large scale
- future ANN tuning complexity

---

# ADR-003 — Repository Pattern

## Status
Accepted

## Context

Direct ORM access from services creates:
- tight coupling
- duplicated queries
- difficult testing
- poor abstraction boundaries

## Decision

Use repositories as DB access layer.

## Consequences

Pros:
- query centralization
- easier testing
- service isolation
- future optimization flexibility

Cons:
- additional abstraction layer
- slightly more boilerplate

---

# ADR-004 — Raw vs Normalized Content Separation

## Status
Accepted

## Context

Normalization logic will evolve over time.

Need ability to:
- replay ingestion
- regenerate embeddings
- debug normalization
- preserve original payloads

## Decision

Store:
- immutable raw JSON payload
- separate normalized fields

## Consequences

Pros:
- replay-safe
- future-proof
- audit-friendly
- easier experimentation

Cons:
- duplicated storage
- larger DB footprint

---

# ADR-005 — Transport Abstraction

## Status
Accepted

## Context

Reddit API access is unstable/restricted.

Need ability to:
- swap transports
- support JSON fallback
- support OAuth later
- support multi-platform ingestion later

## Decision

Separate:
- transport
- normalization
- persistence

## Consequences

Pros:
- platform flexibility
- reduced coupling
- easier migrations
- easier testing

Cons:
- additional architecture complexity

---

# ADR-006 — Idempotent Upsert Ingestion

## Status
Accepted

## Context

Scraping systems frequently:
- retry
- partially fail
- re-fetch data

Need safe re-ingestion.

## Decision

Use unique constraints + upsert behavior.

Keys:
- posts: (source_id, external_id)
- comments: (post_id, external_id)

## Consequences

Pros:
- safe retries
- easier recovery
- reduced duplicates

Cons:
- more complex repository logic

---

# ADR-007 — Transaction-Based Ingestion

## Status
Accepted

## Context

Partial ingestion can corrupt system state:
- orphan comments
- inconsistent jobs
- partial datasets

## Decision

Use transactional ingestion:
- commit only on success
- rollback on failure
- separate failure audit commit

## Consequences

Pros:
- strong consistency
- safe retries
- operational clarity

Cons:
- large transaction overhead for future scale

Future optimization:
- batch ingestion
- chunked commits
- queue partitioning

---

# ADR-008 — Delay Celery Until Observability Exists

## Status
Proposed

## Context

Distributed orchestration introduces:
- debugging complexity
- retry storms
- worker coordination issues

Current system lacks:
- internal inspection APIs
- ingestion observability
- operational dashboards

## Decision

Prioritize inspection/read APIs before queue orchestration.

## Consequences

Pros:
- easier debugging
- clearer operational state
- healthier scaling path

Cons:
- delayed async orchestration