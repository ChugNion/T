from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.pain_point import PainPoint
from app.schemas.pain_point import PainPointCreate, PainPointUpdate


class PainPointRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: PainPointCreate) -> PainPoint:
        row = PainPoint(**data.model_dump())
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get_by_id(self, pain_point_id: UUID) -> PainPoint | None:
        return await self.session.get(PainPoint, pain_point_id)

    async def list_by_subreddit(
        self, subreddit: str, *, limit: int = 50
    ) -> list[PainPoint]:
        result = await self.session.execute(
            select(PainPoint)
            .where(PainPoint.subreddit == subreddit)
            .order_by(PainPoint.mention_count.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def update(self, pain_point_id: UUID, data: PainPointUpdate) -> PainPoint:
        row = await self.get_by_id(pain_point_id)
        if row is None:
            raise NotFoundError(f"PainPoint {pain_point_id} not found")
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete(self, pain_point_id: UUID) -> None:
        row = await self.get_by_id(pain_point_id)
        if row is None:
            raise NotFoundError(f"PainPoint {pain_point_id} not found")
        await self.session.delete(row)
