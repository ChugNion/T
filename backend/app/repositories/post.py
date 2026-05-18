from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.post import Post
from app.schemas.post import PostCreate, PostUpdate


class PostRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: PostCreate) -> Post:
        row = Post(**data.model_dump())
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get_by_id(self, post_id: UUID) -> Post | None:
        return await self.session.get(Post, post_id)

    async def get_by_external_id(self, source_id: UUID, external_id: str) -> Post | None:
        result = await self.session.execute(
            select(Post).where(
                Post.source_id == source_id,
                Post.external_id == external_id,
            )
        )
        return result.scalar_one_or_none()

    async def upsert(
        self, create_data: PostCreate, update_data: PostUpdate
    ) -> tuple[Post, bool]:
        """
        Insert or update by (source_id, external_id).

        Returns (row, created) where created is True on insert.
        """
        existing = await self.get_by_external_id(
            create_data.source_id, create_data.external_id
        )
        if existing is None:
            row = await self.create(create_data)
            return row, True

        for key, value in update_data.model_dump().items():
            setattr(existing, key, value)
        existing.scrape_job_id = create_data.scrape_job_id
        existing.scraped_at = create_data.scraped_at
        existing.subreddit = create_data.subreddit
        await self.session.flush()
        await self.session.refresh(existing)
        return existing, False

    async def list_by_subreddit(
        self, subreddit: str, *, limit: int = 50, offset: int = 0
    ) -> list[Post]:
        result = await self.session.execute(
            select(Post)
            .where(Post.subreddit == subreddit)
            .order_by(Post.scraped_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update(self, post_id: UUID, data: PostUpdate) -> Post:
        row = await self.get_by_id(post_id)
        if row is None:
            raise NotFoundError(f"Post {post_id} not found")
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete(self, post_id: UUID) -> None:
        row = await self.get_by_id(post_id)
        if row is None:
            raise NotFoundError(f"Post {post_id} not found")
        await self.session.delete(row)
