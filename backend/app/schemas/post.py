from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field

from app.schemas.common import IDSchema, SchemaBase, TimestampSchema


class PostCreate(SchemaBase):
    source_id: UUID
    external_id: str = Field(..., max_length=64)
    subreddit: str = Field(..., max_length=100)
    scraped_at: datetime
    scrape_job_id: UUID | None = None
    title: str | None = None
    body: str | None = None
    author: str | None = Field(None, max_length=100)
    url: str | None = None
    score: int = 0
    num_comments: int = 0
    posted_at: datetime | None = None
    normalized_text: str | None = None
    language: str | None = Field(None, max_length=10)
    engagement_score: float | None = None
    processed_at: datetime | None = None
    raw: dict[str, Any] | None = None


class PostUpdate(SchemaBase):
    title: str | None = None
    body: str | None = None
    score: int | None = None
    num_comments: int | None = None
    normalized_text: str | None = None
    language: str | None = None
    engagement_score: float | None = None
    processed_at: datetime | None = None
    raw: dict[str, Any] | None = None


class PostRead(IDSchema, TimestampSchema):
    source_id: UUID
    scrape_job_id: UUID | None
    external_id: str
    subreddit: str
    title: str | None
    body: str | None
    author: str | None
    url: str | None
    score: int
    num_comments: int
    scraped_at: datetime
    posted_at: datetime | None
    normalized_text: str | None
    language: str | None
    engagement_score: float | None
    processed_at: datetime | None
    raw: dict[str, Any] | None
