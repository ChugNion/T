from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.scrape_job import ScrapeJob
from app.schemas.scrape_job import ScrapeJobCreate, ScrapeJobUpdate


class ScrapeJobRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: ScrapeJobCreate) -> ScrapeJob:
        payload = data.model_dump()
        payload["status"] = data.status.value
        row = ScrapeJob(**payload)
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get_by_id(self, job_id: UUID) -> ScrapeJob | None:
        return await self.session.get(ScrapeJob, job_id)

    async def list_by_subreddit(self, subreddit: str, *, limit: int = 50) -> list[ScrapeJob]:
        result = await self.session.execute(
            select(ScrapeJob)
            .where(ScrapeJob.subreddit == subreddit)
            .order_by(ScrapeJob.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def update(self, job_id: UUID, data: ScrapeJobUpdate) -> ScrapeJob:
        row = await self.get_by_id(job_id)
        if row is None:
            raise NotFoundError(f"ScrapeJob {job_id} not found")
        updates = data.model_dump(exclude_unset=True)
        if "status" in updates and updates["status"] is not None:
            updates["status"] = updates["status"].value
        for key, value in updates.items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete(self, job_id: UUID) -> None:
        row = await self.get_by_id(job_id)
        if row is None:
            raise NotFoundError(f"ScrapeJob {job_id} not found")
        await self.session.delete(row)
