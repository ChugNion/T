"""
Source repository — DB access layer for Source entities.

Sources are a small, rarely-changing table (seeded at migration time).
The subreddit discovery query (distinct_subreddits) joins posts to
derive which subreddits have actually been scraped — this powers the
/subreddits inspection endpoint.
"""

from __future__ import annotations

from typing import Sequence
from uuid import UUID

from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.post import Post
from app.models.source import Source


class SourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_name(self, name: str) -> Source | None:
        stmt = select(Source).where(Source.name == name)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, source_id: UUID) -> Source | None:
        stmt = select(Source).where(Source.id == source_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_all(self) -> Sequence[Source]:
        stmt = select(Source).order_by(Source.name)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def distinct_subreddits(self, source_id: UUID) -> list[str]:
        """
        All subreddits that have at least one ingested post.

        Uses the posts.subreddit column directly — no separate
        subreddits table needed at MVP scale. Returns sorted list
        for deterministic /subreddits responses.

        Index used: ix_posts_subreddit_scraped covers (subreddit, scraped_at).
        Postgres can satisfy a DISTINCT ON subreddit from that index
        without a seq-scan when the table is large.
        """
        stmt = (
            select(distinct(Post.subreddit))
            .where(
                Post.source_id == source_id,
                Post.subreddit.isnot(None),
            )
            .order_by(Post.subreddit)
        )
        result = await self.session.execute(stmt)
        return [row[0] for row in result]
