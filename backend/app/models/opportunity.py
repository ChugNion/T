"""Startup / business idea generated from a pain point."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.pain_point import PainPoint


class Opportunity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "opportunities"
    __table_args__ = (
        Index("ix_opportunities_overall_score", "overall_score"),
        Index("ix_opportunities_pain_point", "pain_point_id"),
    )

    pain_point_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("pain_points.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    pitch: Mapped[str | None] = mapped_column(Text)
    target_user: Mapped[str | None] = mapped_column(Text)
    monetization_hint: Mapped[str | None] = mapped_column(Text)
    feasibility_score: Mapped[float | None] = mapped_column(Float)
    market_score: Mapped[float | None] = mapped_column(Float)
    overall_score: Mapped[float | None] = mapped_column(Float)

    pain_point: Mapped[PainPoint] = relationship(back_populates="opportunities")
