"""Detected recurring problem / frustration from discussions."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Float, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from pgvector.sqlalchemy import Vector

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.opportunity import Opportunity

# sentence-transformers all-MiniLM-L6-v2 dimension
EMBEDDING_DIMENSION = 384


class PainPoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "pain_points"
    __table_args__ = (
        Index("ix_pain_points_subreddit_mentions", "subreddit", "mention_count"),
        Index("ix_pain_points_label_subreddit", "label", "subreddit"),
    )

    label: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    subreddit: Mapped[str | None] = mapped_column(String(100))
    mention_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    severity_score: Mapped[float | None] = mapped_column(Float)
    evidence_post_ids: Mapped[list[uuid.UUID] | None] = mapped_column(
        ARRAY(UUID(as_uuid=True)),
        nullable=True,
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    # Populated in Phase 2 — nullable for MVP
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIMENSION))

    opportunities: Mapped[list[Opportunity]] = relationship(
        back_populates="pain_point",
        cascade="all, delete-orphan",
    )
