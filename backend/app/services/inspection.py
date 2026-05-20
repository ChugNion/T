"""
InspectionService — read-only orchestration for M3C inspection API.

Responsibilities
----------------
* Coordinates multiple repositories; routes stay at ≤5 lines of logic.
* Owns N+1 prevention: no relationship access outside explicit eager loads.
* Zero HTTP concepts (no Request, Response, status codes).
* Returns schema types (Pydantic), never ORM models.

N+1 audit
---------
list_jobs       → 1 query (ScrapeJobRepository.list)
get_job         → 1 query (get_by_id)
list_posts      → 1 query (list_by_subreddit OR list_recent)
get_post        → 1 query (get_with_comments joinedload)
subreddit_summaries → 1 GROUP BY + N job lookups (N = subreddit count)
                   Documented bounded loop; window-function path in comments.
system_stats    → 6 aggregate queries; /stats is low-frequency admin only.

The bounded loop in subreddit_summaries
-----------------------------------------
MVP starter subreddits: SaaS, Entrepreneur, startups, SideProject (4–8).
At N=8: 9 total queries, all indexed. Acceptable.
Threshold to replace: N > 30 subreddits.

Replacement (single query, any N):
    SELECT DISTINCT ON (subreddit)
        subreddit, id, status, finished_at, posts_fetched
    FROM scrape_jobs
    WHERE status = 'done'
    ORDER BY subreddit, finished_at DESC;
"""

from __future__ import annotations

import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scrape_job import ScrapeJobStatus
from app.repositories.comment import CommentRepository
from app.repositories.post import PostRepository
from app.repositories.scrape_job import ScrapeJobRepository
from app.repositories.source import SourceRepository
from app.schemas.inspection import (
    CommentResponse,
    IngestionHealthStats,
    PaginatedResponse,
    PostDetailResponse,
    PostResponse,
    ScrapeJobDetailResponse,
    ScrapeJobResponse,
    SourceResponse,
    SubredditStats,
    SystemStatsResponse,
)

logger = logging.getLogger(__name__)

REDDIT_SOURCE = "reddit"


class InspectionService:
    """
    Instantiated per-request with the request-scoped AsyncSession.
    All repositories share the same session → same transaction context.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.sources = SourceRepository(session)
        self.jobs = ScrapeJobRepository(session)
        self.posts = PostRepository(session)
        self.comments = CommentRepository(session)

    # ------------------------------------------------------------------
    # Sources
    # ------------------------------------------------------------------

    async def list_sources(self) -> list[SourceResponse]:
        rows = await self.sources.list_all()
        return [SourceResponse.model_validate(r) for r in rows]

    # ------------------------------------------------------------------
    # ScrapeJobs
    # ------------------------------------------------------------------

    async def list_jobs(
        self,
        *,
        status: str | None = None,
        subreddit: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[ScrapeJobResponse]:
        """
        SQL: SELECT ... FROM scrape_jobs
             [WHERE status = :status] [AND subreddit = :subreddit]
             ORDER BY created_at DESC
             LIMIT :limit OFFSET :offset;

        Index: ix_scrape_jobs_status_created (status, created_at DESC)
        Covers: WHERE status + ORDER BY created_at in one index scan.
        Subreddit filter is a post-filter on the index result set.
        """
        parsed_status: ScrapeJobStatus | None = None
        if status is not None:
            try:
                parsed_status = ScrapeJobStatus(status)
            except ValueError:
                # Unknown status value → return empty, not 500
                logger.warning("Unknown job status filter: %s", status)
                return PaginatedResponse(items=[], limit=limit, offset=offset)

        rows = await self.jobs.list(
            status=parsed_status,
            subreddit=subreddit,
            limit=limit,
            offset=offset,
        )
        return PaginatedResponse(
            items=[ScrapeJobResponse.model_validate(r) for r in rows],
            limit=limit,
            offset=offset,
        )

    async def get_job(self, job_id: UUID) -> ScrapeJobDetailResponse | None:
        """
        SQL: SELECT ... FROM scrape_jobs WHERE id = :job_id;
        Index: PK on scrape_jobs.id — point lookup, O(1).
        """
        row = await self.jobs.get_by_id(job_id)
        if row is None:
            return None
        return ScrapeJobDetailResponse.model_validate(row)

    # ------------------------------------------------------------------
    # Posts
    # ------------------------------------------------------------------

    async def list_posts(
        self,
        *,
        subreddit: str | None = None,
        source_id: UUID | None = None,
        sort_by: str = "scraped_at",
        limit: int = 25,
        offset: int = 0,
        since: datetime | None = None,
    ) -> PaginatedResponse[PostResponse]:
        """
        Two paths depending on subreddit filter:

        WITH subreddit:
            SQL: SELECT ... FROM posts
                 WHERE subreddit = :sub
                 ORDER BY :sort_col DESC
                 LIMIT :limit OFFSET :offset;
            Index: ix_posts_subreddit_scraped — covers WHERE + ORDER BY
                   when sort_by='scraped_at'. Other sort columns require
                   a post-filter sort on the subreddit subset.

        WITHOUT subreddit (cross-source feed):
            SQL: SELECT ... FROM posts
                 [WHERE source_id = :sid] [AND scraped_at > :since]
                 ORDER BY scraped_at DESC
                 LIMIT :limit OFFSET :offset;
            Index: ix_posts_source_scraped when source_id provided.
                   No source_id → seq-scan with sort. Acceptable at MVP.
                   Add ix_posts_scraped_at if cross-source feeds grow.

        No comments accessed here — PostResponse has no comments field.
        Zero N+1 risk on this path.
        """
        if subreddit:
            rows = await self.posts.list_by_subreddit(
                subreddit,
                limit=limit,
                offset=offset,
                sort_by=sort_by,
            )
        else:
            rows = await self.posts.list_recent(
                source_id=source_id,
                limit=limit,
                offset=offset,
                since=since,
            )
        return PaginatedResponse(
            items=[PostResponse.model_validate(r) for r in rows],
            limit=limit,
            offset=offset,
        )

    async def get_post(self, post_id: UUID) -> PostDetailResponse | None:
        """
        SQL emitted (single query via joinedload):
            SELECT posts.id, posts.source_id, ..., posts.normalized_text,
                   comments.id, comments.post_id, comments.body, ...
            FROM posts
            LEFT OUTER JOIN comments ON comments.post_id = posts.id
            WHERE posts.id = :post_id;

        Then: result.unique().scalar_one_or_none()
          .unique() collapses the duplicated post columns (one per comment
          row in the JOIN result) into a single Post object with
          post.comments populated as a list.

        Index path:
          - posts.id PK → point lookup
          - comments.post_id FK index → index scan for join

        No second query for comments. No lazy load. No MissingGreenlet risk.

        The comments are mapped via Field(default_factory=list) on
        PostDetailResponse — see schema docstring.
        """
        row = await self.posts.get_with_comments(post_id)
        if row is None:
            return None

        # Map ORM → schema explicitly; do not access row.comments lazily
        # after this point — they are already loaded by joinedload above.
        detail = PostDetailResponse.model_validate(row)
        detail.comments = [
            CommentResponse.model_validate(c) for c in (row.comments or [])
        ]
        return detail

    # ------------------------------------------------------------------
    # Subreddits
    # ------------------------------------------------------------------

    async def subreddit_summaries(
        self,
        source_name: str = REDDIT_SOURCE,
    ) -> list[SubredditStats]:
        """
        Builds per-subreddit stats with latest job status.

        Step 1 (1 query — GROUP BY):
            SELECT subreddit,
                   COUNT(id)              AS post_count,
                   AVG(engagement_score)  AS avg_engagement,
                   MAX(scraped_at)        AS last_scraped_at
            FROM posts
            WHERE subreddit IS NOT NULL
            GROUP BY subreddit
            ORDER BY COUNT(id) DESC;

        Step 2 (N queries — bounded loop):
            For each subreddit:
                SELECT * FROM scrape_jobs
                WHERE subreddit = :sub AND status = 'done'
                ORDER BY finished_at DESC LIMIT 1;

        Total queries: 1 + N (N = distinct subreddit count).
        At N=8: 9 queries. Acceptable.

        Window-function replacement at N > 30:
            SELECT DISTINCT ON (subreddit)
                subreddit, id, status, finished_at
            FROM scrape_jobs
            WHERE status = 'done'
            ORDER BY subreddit, finished_at DESC;
        → reduces to 2 total queries at any N.
        """
        source = await self.sources.get_by_name(source_name)
        if source is None:
            logger.warning("Source '%s' not found — returning empty subreddit list", source_name)
            return []

        # Step 1: aggregate post stats
        stats_rows = await self.posts.subreddit_stats()

        # Step 2: latest job per subreddit (bounded — see docstring)
        results: list[SubredditStats] = []
        for row in stats_rows:
            sub = row["subreddit"]
            latest_job = await self.jobs.get_latest_for_subreddit(sub)
            results.append(
                SubredditStats(
                    subreddit=sub,
                    post_count=int(row["post_count"]),
                    avg_engagement=(
                        float(row["avg_engagement"])
                        if row["avg_engagement"] is not None
                        else None
                    ),
                    last_scraped_at=row["last_scraped_at"],
                    last_job_status=(
                        str(latest_job.status) if latest_job else None
                    ),
                )
            )
        return results

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    async def system_stats(self) -> SystemStatsResponse:
        """
        Six aggregate queries — all O(1) or O(distinct values).
        /stats is admin-only, not a dashboard polling target.

        If it becomes a polling target, add:
            @lru_cache(ttl=30)  or Redis cache key "stats:system"
        to avoid 6 queries per client poll cycle.

        Queries issued:
          1. SELECT COUNT(*) FROM posts;
          2. SELECT COUNT(*) FROM comments;
          3. SELECT COUNT(*) FROM scrape_jobs;
          4. SELECT status, COUNT(id) FROM scrape_jobs GROUP BY status;
          5. SELECT subreddit, COUNT, AVG, MAX FROM posts GROUP BY subreddit;
          6. SELECT * FROM scrape_jobs WHERE status='failed'
                ORDER BY created_at DESC LIMIT 5;
        """
        total_posts = await self.posts.count_all()
        total_comments = await self.comments.count_all()
        total_jobs = await self.jobs.count_all()
        jobs_by_status = await self.jobs.count_by_status()
        sub_stats = await self.posts.subreddit_stats()
        failed_rows = await self.jobs.list_recent_failed(limit=5)

        return SystemStatsResponse(
            ingestion=IngestionHealthStats(
                total_posts=total_posts,
                total_comments=total_comments,
                total_jobs=total_jobs,
                jobs_by_status=jobs_by_status,
                subreddits_tracked=len(sub_stats),
                recent_failures=[
                    ScrapeJobResponse.model_validate(r) for r in failed_rows
                ],
            )
        )
