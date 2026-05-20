"""
M3C — Internal Inspection API routes.

Design rules for this module
-----------------------------
* Routes are thin: validate input → call service → return schema.
  No business logic, no direct repository access, no SQL.
* All query parameters are whitelisted with explicit type annotations
  so FastAPI generates accurate OpenAPI docs automatically.
* 404 responses come from explicit `raise HTTPException` after the
  service returns None — never from uncaught ORM exceptions.
* sort_by is validated against a Literal type so unknown values
  return 422 (validation error) not 500 (sort column KeyError).
* since parameter accepts ISO-8601 string → datetime via FastAPI's
  automatic Query parsing. No manual strptime needed.

HTTP semantics
--------------
All endpoints are GET — read-only, safe, idempotent.
No write endpoints in M3C (ADR-008: observability before automation).

Pagination contract
-------------------
Response envelope: { items: [...], limit: int, offset: int }
total is absent — see PaginatedResponse docstring for rationale.
Clients detect last page: len(items) < limit.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import DbSession
from app.schemas.inspection import (
    PaginatedResponse,
    PostDetailResponse,
    PostResponse,
    ScrapeJobDetailResponse,
    ScrapeJobResponse,
    SourceResponse,
    SubredditStats,
    SystemStatsResponse,
)
from app.services.inspection import InspectionService

router = APIRouter(tags=["inspection"])


# ---------------------------------------------------------------------------
# Dependency: InspectionService per request
# ---------------------------------------------------------------------------

def get_inspection_service(session: DbSession) -> InspectionService:
    """
    FastAPI dependency: constructs InspectionService with the
    request-scoped AsyncSession injected by DbSession.

    Why a dependency function rather than instantiating in each route:
    - Keeps route signatures clean
    - Makes service swappable in tests via app.dependency_overrides
    - Consistent with the pattern established in health.py
    """
    return InspectionService(session)


InspectionDep = Depends(get_inspection_service)


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

@router.get(
    "/sources",
    response_model=list[SourceResponse],
    summary="List all registered data sources",
    description=(
        "Returns all sources seeded in the database (e.g. 'reddit'). "
        "Sources are created by migrations, not by the API."
    ),
)
async def list_sources(
    svc: InspectionService = InspectionDep,
) -> list[SourceResponse]:
    return await svc.list_sources()


# ---------------------------------------------------------------------------
# ScrapeJobs
# ---------------------------------------------------------------------------

@router.get(
    "/scrape-jobs",
    response_model=PaginatedResponse[ScrapeJobResponse],
    summary="List scrape jobs",
    description=(
        "Paginated list of ingestion jobs, newest first. "
        "Filter by status (pending|running|done|failed) and/or subreddit. "
        "Use to monitor ingestion pipeline health."
    ),
)
async def list_scrape_jobs(
    status: str | None = Query(
        default=None,
        description="Filter by job status: pending | running | done | failed",
    ),
    subreddit: str | None = Query(
        default=None,
        description="Filter by subreddit name (without r/ prefix)",
    ),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    svc: InspectionService = InspectionDep,
) -> PaginatedResponse[ScrapeJobResponse]:
    return await svc.list_jobs(
        status=status,
        subreddit=subreddit,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/scrape-jobs/{job_id}",
    response_model=ScrapeJobDetailResponse,
    summary="Get a single scrape job",
    responses={404: {"description": "Job not found"}},
)
async def get_scrape_job(
    job_id: UUID,
    svc: InspectionService = InspectionDep,
) -> ScrapeJobDetailResponse:
    result = await svc.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scrape job {job_id} not found",
        )
    return result


# ---------------------------------------------------------------------------
# Posts
# ---------------------------------------------------------------------------

SortBy = Literal["scraped_at", "score", "engagement_score"]


@router.get(
    "/posts",
    response_model=PaginatedResponse[PostResponse],
    summary="List ingested posts",
    description=(
        "Paginated post list. Filter by subreddit for index-covered queries "
        "(ix_posts_subreddit_scraped). Without subreddit, returns cross-source "
        "feed ordered by scraped_at DESC. "
        "Use since= for incremental dashboard polling. "
        "normalized_text excluded from list — present in detail only."
    ),
)
async def list_posts(
    subreddit: str | None = Query(
        default=None,
        description="Filter to a single subreddit (without r/ prefix)",
    ),
    sort_by: SortBy = Query(
        default="scraped_at",
        description="Sort column: scraped_at | score | engagement_score",
    ),
    since: datetime | None = Query(
        default=None,
        description="Return posts scraped after this ISO-8601 timestamp (incremental polling)",
    ),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    svc: InspectionService = InspectionDep,
) -> PaginatedResponse[PostResponse]:
    return await svc.list_posts(
        subreddit=subreddit,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
        since=since,
    )


@router.get(
    "/posts/{post_id}",
    response_model=PostDetailResponse,
    summary="Get a single post with its comments",
    description=(
        "Returns the post plus all ingested comments in ONE SQL query "
        "(LEFT JOIN via joinedload). normalized_text included. raw JSONB never exposed."
    ),
    responses={404: {"description": "Post not found"}},
)
async def get_post(
    post_id: UUID,
    svc: InspectionService = InspectionDep,
) -> PostDetailResponse:
    result = await svc.get_post(post_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Post {post_id} not found",
        )
    return result


# ---------------------------------------------------------------------------
# Subreddits
# ---------------------------------------------------------------------------

@router.get(
    "/subreddits",
    response_model=list[SubredditStats],
    summary="List tracked subreddits with aggregate stats",
    description=(
        "Derives tracked subreddits from actual ingested posts. "
        "Returns post count, avg engagement, last scrape time, and last job status "
        "per subreddit. No separate subreddits table needed. "
        "Implementation: 1 GROUP BY + N bounded job lookups (N = subreddit count)."
    ),
)
async def list_subreddits(
    svc: InspectionService = InspectionDep,
) -> list[SubredditStats]:
    return await svc.subreddit_summaries()


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

@router.get(
    "/stats",
    response_model=SystemStatsResponse,
    summary="Operational health snapshot",
    description=(
        "Admin aggregate: total posts/comments/jobs, job counts by status, "
        "subreddits tracked, recent failures. "
        "Runs 6 aggregate queries — low-frequency admin only. "
        "Add Redis TTL cache if this becomes a dashboard polling target."
    ),
)
async def get_stats(
    svc: InspectionService = InspectionDep,
) -> SystemStatsResponse:
    return await svc.system_stats()
