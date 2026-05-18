from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.source import Source
from app.schemas.source import SourceCreate, SourceUpdate


class SourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: SourceCreate) -> Source:
        row = Source(**data.model_dump())
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get_by_id(self, source_id: UUID) -> Source | None:
        return await self.session.get(Source, source_id)

    async def get_by_name(self, name: str) -> Source | None:
        result = await self.session.execute(select(Source).where(Source.name == name))
        return result.scalar_one_or_none()

    async def list_active(self, *, limit: int = 100) -> list[Source]:
        result = await self.session.execute(
            select(Source).where(Source.is_active.is_(True)).limit(limit)
        )
        return list(result.scalars().all())

    async def update(self, source_id: UUID, data: SourceUpdate) -> Source:
        row = await self.get_by_id(source_id)
        if row is None:
            raise NotFoundError(f"Source {source_id} not found")
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete(self, source_id: UUID) -> None:
        row = await self.get_by_id(source_id)
        if row is None:
            raise NotFoundError(f"Source {source_id} not found")
        await self.session.delete(row)
