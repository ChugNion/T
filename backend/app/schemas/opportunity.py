from uuid import UUID

from pydantic import Field

from app.schemas.common import IDSchema, SchemaBase, TimestampSchema


class OpportunityCreate(SchemaBase):
    pain_point_id: UUID
    title: str = Field(..., max_length=255)
    pitch: str | None = None
    target_user: str | None = None
    monetization_hint: str | None = None
    feasibility_score: float | None = Field(None, ge=0.0, le=10.0)
    market_score: float | None = Field(None, ge=0.0, le=10.0)
    overall_score: float | None = Field(None, ge=0.0, le=10.0)


class OpportunityUpdate(SchemaBase):
    title: str | None = Field(None, max_length=255)
    pitch: str | None = None
    target_user: str | None = None
    monetization_hint: str | None = None
    feasibility_score: float | None = Field(None, ge=0.0, le=10.0)
    market_score: float | None = Field(None, ge=0.0, le=10.0)
    overall_score: float | None = Field(None, ge=0.0, le=10.0)


class OpportunityRead(IDSchema, TimestampSchema):
    pain_point_id: UUID
    title: str
    pitch: str | None
    target_user: str | None
    monetization_hint: str | None
    feasibility_score: float | None
    market_score: float | None
    overall_score: float | None
