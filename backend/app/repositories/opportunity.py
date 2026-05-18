from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.opportunity import Opportunity
from app.schemas.opportunity import OpportunityCreate, OpportunityUpdate


class OpportunityRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, data: OpportunityCreate) -> Opportunity:
        row = Opportunity(**data.model_dump())
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def get_by_id(self, opportunity_id: UUID) -> Opportunity | None:
        return await self.session.get(Opportunity, opportunity_id)

    async def list_top_scored(self, *, limit: int = 20) -> list[Opportunity]:
        result = await self.session.execute(
            select(Opportunity)
            .where(Opportunity.overall_score.is_not(None))
            .order_by(Opportunity.overall_score.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_pain_point(self, pain_point_id: UUID) -> list[Opportunity]:
        result = await self.session.execute(
            select(Opportunity).where(Opportunity.pain_point_id == pain_point_id)
        )
        return list(result.scalars().all())

    async def update(self, opportunity_id: UUID, data: OpportunityUpdate) -> Opportunity:
        row = await self.get_by_id(opportunity_id)
        if row is None:
            raise NotFoundError(f"Opportunity {opportunity_id} not found")
        for key, value in data.model_dump(exclude_unset=True).items():
            setattr(row, key, value)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def delete(self, opportunity_id: UUID) -> None:
        row = await self.get_by_id(opportunity_id)
        if row is None:
            raise NotFoundError(f"Opportunity {opportunity_id} not found")
        await self.session.delete(row)
