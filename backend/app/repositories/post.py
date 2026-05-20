"""
Post repository — DB access layer for Post entities.

Query design notes
------------------
* list_by_subreddit: single SELECT with ORDER BY + LIMIT/OFFSET.
  No separate COUNT query on the hot path — callers who need totals
  call count_by_subreddit() explicitly (used by /stats only).

* get_with_comments: uses joinedload so SQLAlchemy emits one
  SELECT posts JOIN comments rather than 1 + N comment selects.
  This is the critical anti-N+1 pattern for the detail endpoint.

* list_recent: cross-subreddit feed ordered by scraped_at DESC.
  Backed by ix_posts_source_scraped index.

All methods accept a limit ceiling (MAX_LIMIT) to prevent accidental
full-table scans from the API layer.
"""

from __future__ import annotations

from datetime import datetime
from typing import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.post import Post

MAX_LIMIT = 200


class PostRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Read — list
    # ------------------------------------------------------------------

    async def list_by_subreddit(
        self,
        subreddit: str,
        *,
        limit: int = 25,
        offset: int = 0,
        sort_by: str = "scraped_at",
    ) -> Sequence[Post]:
        """
        Paginated post list for a subreddit.

        sort_by options: "scraped_at" | "score" | "engagement_score"
        Backed by ix_posts_subreddit_scraped (subreddit, scraped_at DESC).
        For score/engagement sorts a seq-scan over the subreddit subset
        is acceptable at MVP scale; add partial indexes later if needed.
        """
        limit = min(limit, MAX_LIMIT)
        col = _sort_column(sort_by)
        stmt = (
            select(Post)
            .where(Post.subreddit == subreddit)
            .order_by(col.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_recent(
        self,
        *,
        source_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
        since: datetime | None = None,
    ) -> Sequence[Post]:
        """
        Cross-subreddit feed, newest first.
        Optional source_id filter uses ix_posts_source_scraped.
        Optional since filter for incremental dashboard polling.
        """
        limit = min(limit, MAX_LIMIT)
        stmt = select(Post).order_by(Post.scraped_at.desc())
        if source_id is not None:
            stmt = stmt.where(Post.source_id == source_id)
        if since is not None:
            stmt = stmt.where(Post.scraped_at > since)
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    # ------------------------------------------------------------------
    # Read — single
    # ------------------------------------------------------------------

    async def get_by_id(self, post_id: UUID) -> Post | None:
        stmt = select(Post).where(Post.id == post_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_comments(self, post_id: UUID) -> Post | None:
        """
        Fetch post + all comments in ONE query (joinedload).

        SQLAlchemy emits:
            SELECT posts.*, comments.*
            FROM posts
            LEFT OUTER JOIN comments ON comments.post_id = posts.id
            WHERE posts.id = :id

        This avoids the N+1 that would occur if the route handler
        accessed post.comments lazily after fetching the post row.
        The relationship must be declared with lazy="selectin" or
        we use explicit joinedload here. We use joinedload so the
        caller doesn't need to remember to eager-load — the
        repository owns that decision.
        """
        stmt = (
            select(Post)
            .options(joinedload(Post.comments))
            .where(Post.id == post_id)
        )
        result = await self.session.execute(stmt)
        return result.unique().scalar_one_or_none()

    async def get_by_external_id(self, source_id: UUID, external_id: str) -> Post | None:
        stmt = select(Post).where(
            Post.source_id == source_id,
            Post.external_id == external_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    # ------------------------------------------------------------------
    # Aggregates — used only by /stats, not on list hot-paths
    # ------------------------------------------------------------------

    async def count_by_subreddit(self, subreddit: str) -> int:
        stmt = select(func.count()).select_from(Post).where(Post.subreddit == subreddit)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def count_all(self, source_id: UUID | None = None) -> int:
        stmt = select(func.count()).select_from(Post)
        if source_id is not None:
            stmt = stmt.where(Post.source_id == source_id)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def subreddit_stats(self) -> list[dict]:
        """
        Per-subreddit aggregate: post count + avg engagement.

        Single GROUP BY query — called only from /stats.
        Returns raw dicts because this is a projection, not an entity.

        Future: add a materialized view or scheduled job to cache
        this when post counts exceed ~100k.
        """
        stmt = (
            select(
                Post.subreddit,
                func.count(Post.id).label("post_count"),
                func.avg(Post.engagement_score).label("avg_engagement"),
                func.max(Post.scraped_at).label("last_scraped_at"),
            )
            .where(Post.subreddit.isnot(None))
            .group_by(Post.subreddit)
            .order_by(func.count(Post.id).desc())
        )
        result = await self.session.execute(stmt)
        rows = result.mappings().all()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Write — upsert (used by ingestion service)
    # ------------------------------------------------------------------

    async def upsert(
        self,
        create_data,
        update_data,
    ) -> tuple[Post, bool]:
        """
        Insert or update by (source_id, external_id).
        Returns (post, created: bool).

        Delegates to INSERT ... ON CONFLICT DO UPDATE via
        the dialect-specific implementation in the concrete
        repository that owns write logic.

        NOTE: the full upsert implementation lives in the
        ingestion-facing repository. This base class exposes
        the interface so InspectionService can stay read-only.
        """
        raise NotImplementedError("Use the write repository for upserts")


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _sort_column(sort_by: str):
    """Map API sort_by param to ORM column. Whitelist — no injection."""
    _map = {
        "scraped_at": Post.scraped_at,
        "score": Post.score,
        "engagement_score": Post.engagement_score,
    }
    return _map.get(sort_by, Post.scraped_at)
