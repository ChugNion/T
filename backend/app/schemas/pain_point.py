from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import IDSchema, SchemaBase, TimestampSchema


class PainPointCreate(SchemaBase):
    label: str = Field(..., max_length=255)
    description: str | None = None
    subreddit: str | None = Field(None, max_length=100)
    mention_count: int = 1
    severity_score: float | None = Field(None, ge=0.0, le=1.0)
    evidence_post_ids: list[UUID] = Field(default_factory=list)
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None


class PainPointUpdate(SchemaBase):
    description: str | None = None
    mention_count: int | None = None
    severity_score: float | None = Field(None, ge=0.0, le=1.0)
    evidence_post_ids: list[UUID] | None = None
    last_seen_at: datetime | None = None


class PainPointRead(IDSchema, TimestampSchema):
    label: str
    description: str | None
    subreddit: str | None
    mention_count: int
    severity_score: float | None
    evidence_post_ids: list[UUID] | None
    first_seen_at: datetime
    last_seen_at: datetime
    has_embedding: bool = False

    @classmethod
    def from_orm_with_embedding_flag(cls, obj) -> "PainPointRead":
        data = PainPointRead.model_validate(obj)
        return data.model_copy(
            update={"has_embedding": obj.embedding is not None}
        )
