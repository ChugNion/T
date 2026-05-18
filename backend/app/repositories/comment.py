from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.comment import Comment
from app.schemas.comment import CommentCreate, CommentUpdate


class CommentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: CommentCreate) -> Comment:
        row = Comment(**data.model_dump())
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get_by_id(self, comment_id: UUID) -> Comment | None:
        return await self.session.get(Comment, comment_id)

    async def get_by_external_id(
        self, post_id: UUID, external_id: str
    ) -> Comment | None:
        result = await self.session.execute(
            select(Comment).where(
                Comment.post_id == post_id,
                Comment.external_id == external_id,
            )
        )
        return result.scalar_one_or_none()

    async def upsert(
        self, create_data: CommentCreate, update_data: CommentUpdate
    ) -> tuple[Comment, bool]:
        """Insert or update by (post_id, external_id). Returns (row, created)."""
        existing = await self.get_by_external_id(
            create_data.post_id, create_data.external_id
        )
        if existing is None:
            row = await self.create(create_data)
            return row, True

        for key, value in update_data.model_dump().items():
            setattr(existing, key, value)
        await self.session.flush()
        await self.session.refresh(existing)
        return existing, False

    async def list_by_post(self, post_id: UUID, *, limit: int = 100) -> list[Comment]:
        result = await self.session.execute(
            select(Comment)
            .where(Comment.post_id == post_id)
            .order_by(Comment.score.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def update(self, comment_id: UUID, data: CommentUpdate) -> Comment:
        row = await self.get_by_id(comment_id)
        if row is None:
            raise NotFoundError(f"Comment {comment_id} not found")
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete(self, comment_id: UUID) -> None:
        row = await self.get_by_id(comment_id)
        if row is None:
            raise NotFoundError(f"Comment {comment_id} not found")
        await self.session.delete(row)
