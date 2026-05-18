"""Ingestion run results — service layer DTOs."""

from uuid import UUID

from pydantic import Field

from app.schemas.common import SchemaBase


class IngestionStats(SchemaBase):
    posts_created: int = 0
    posts_updated: int = 0
    comments_created: int = 0
    comments_updated: int = 0


class IngestionResult(SchemaBase):
    job_id: UUID
    subreddit: str
    source_id: UUID
    transport: str
    status: str
    stats: IngestionStats = Field(default_factory=IngestionStats)
