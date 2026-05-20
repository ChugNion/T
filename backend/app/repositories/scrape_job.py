"""
ScrapeJob repository — DB access layer for ScrapeJob entities.

Query patterns
--------------
* list: paginated, filterable by status + subreddit.
  Backed by ix_scrape_jobs_status_created (status, created_at DESC).

* recent_failed: quick access to failure audit rows.
  Used by /stats to surface operational health.

* count_by_status: GROUP BY status aggregate for /stats dashboard card.
  Single query, not N separate counts.
"""

from __future__ import annotations

from typing import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scrape_job import ScrapeJob, ScrapeJobStatus

MAX_LIMIT = 100


class ScrapeJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_by_id(self, job_id: UUID) -> ScrapeJob | None:
        stmt = select(ScrapeJob).where(ScrapeJob.id == job_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list(
        self,
        *,
        status: ScrapeJobStatus | None = None,
        subreddit: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Sequence[ScrapeJob]:
        """
        Paginated job list, newest first.

        Filtering by status uses ix_scrape_jobs_status_created.
        Filtering by subreddit is a post-filter; add a composite index
        (subreddit, created_at) if subreddit-scoped views become frequent.
        """
        limit = min(limit, MAX_LIMIT)
        stmt = select(ScrapeJob).order_by(ScrapeJob.created_at.desc())
        if status is not None:
            stmt = stmt.where(ScrapeJob.status == status)
        if subreddit is not None:
            stmt = stmt.where(ScrapeJob.subreddit == subreddit)
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_recent_failed(self, *, limit: int = 10) -> Sequence[ScrapeJob]:
        """Latest FAILED jobs for operational alerting in /stats."""
        stmt = (
            select(ScrapeJob)
            .where(ScrapeJob.status == ScrapeJobStatus.FAILED)
            .order_by(ScrapeJob.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_latest_for_subreddit(self, subreddit: str) -> ScrapeJob | None:
        """Most recent completed job for a subreddit — used by /subreddits."""
        stmt = (
            select(ScrapeJob)
            .where(
                ScrapeJob.subreddit == subreddit,
                ScrapeJob.status == ScrapeJobStatus.DONE,
            )
            .order_by(ScrapeJob.finished_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Aggregates
    # ------------------------------------------------------------------

    async def count_by_status(self) -> dict[str, int]:
        """
        Single GROUP BY query → {status: count}.
        Called only from /stats — not on list hot-paths.
        """
        stmt = (
            select(ScrapeJob.status, func.count(ScrapeJob.id).label("n"))
            .group_by(ScrapeJob.status)
        )
        result = await self.session.execute(stmt)
        return {str(row.status): row.n for row in result}

    async def count_all(self) -> int:
        stmt = select(func.count()).select_from(ScrapeJob)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    # ------------------------------------------------------------------
    # Write — used by ingestion service
    # ------------------------------------------------------------------

    async def create(self, data) -> ScrapeJob:
        job = ScrapeJob(**data.model_dump())
        self.session.add(job)
        await self.session.flush()
        return job

    async def update(self, job_id: UUID, data) -> ScrapeJob | None:
        job = await self.get_by_id(job_id)
        if job is None:
            return None
        for field, value in data.model_dump(exclude_none=True).items():
            setattr(job, field, value)
        await self.session.flush()
        return job
