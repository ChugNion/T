from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.models.scrape_job import ScrapeJobStatus
from app.schemas.common import IDSchema, SchemaBase, TimestampSchema


class ScrapeJobCreate(SchemaBase):
    source_id: UUID
    subreddit: str = Field(..., max_length=100)
    status: ScrapeJobStatus = ScrapeJobStatus.PENDING


class ScrapeJobUpdate(SchemaBase):
    status: ScrapeJobStatus | None = None
    posts_fetched: int | None = None
    comments_fetched: int | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class ScrapeJobRead(IDSchema, TimestampSchema):
    source_id: UUID
    subreddit: str
    status: str
    posts_fetched: int
    comments_fetched: int
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
