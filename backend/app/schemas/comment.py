from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field

from app.schemas.common import IDSchema, SchemaBase, TimestampSchema


class CommentCreate(SchemaBase):
    post_id: UUID
    external_id: str = Field(..., max_length=64)
    body: str | None = None
    author: str | None = Field(None, max_length=100)
    score: int = 0
    posted_at: datetime | None = None
    normalized_text: str | None = None
    language: str | None = Field(None, max_length=10)
    processed_at: datetime | None = None
    raw: dict[str, Any] | None = None


class CommentUpdate(SchemaBase):
    body: str | None = None
    score: int | None = None
    normalized_text: str | None = None
    language: str | None = None
    processed_at: datetime | None = None
    raw: dict[str, Any] | None = None


class CommentRead(IDSchema, TimestampSchema):
    post_id: UUID
    external_id: str
    body: str | None
    author: str | None
    score: int
    posted_at: datetime | None
    normalized_text: str | None
    language: str | None
    processed_at: datetime | None
    raw: dict[str, Any] | None
