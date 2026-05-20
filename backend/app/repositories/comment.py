"""
Comment repository — DB access layer for Comment entities.

All reads are scoped to a parent post_id to avoid cross-post
comment scans. The primary query pattern is list_by_post which
is called after get_with_comments (joinedload) only when callers
need comments independently of the parent post.
"""

from __future__ import annotations

from typing import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.comment import Comment

MAX_LIMIT = 500


class CommentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_post(
        self,
        post_id: UUID,
        *,
        limit: int = 100,
        offset: int = 0,
    ) -> Sequence[Comment]:
        """
        All comments for a post, ordered by score DESC.
        Backed by the FK index on comments.post_id (created by migration).
        """
        limit = min(limit, MAX_LIMIT)
        stmt = (
            select(Comment)
            .where(Comment.post_id == post_id)
            .order_by(Comment.score.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count_by_post(self, post_id: UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(Comment)
            .where(Comment.post_id == post_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def count_all(self) -> int:
        stmt = select(func.count()).select_from(Comment)
        result = await self.session.execute(stmt)
        return result.scalar_one()
