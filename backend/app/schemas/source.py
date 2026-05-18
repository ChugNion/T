from typing import Any
from uuid import UUID

from pydantic import Field

from app.schemas.common import IDSchema, SchemaBase, TimestampSchema


class SourceCreate(SchemaBase):
    name: str = Field(..., max_length=50)
    display_name: str | None = Field(None, max_length=100)
    description: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class SourceUpdate(SchemaBase):
    display_name: str | None = None
    description: str | None = None
    config: dict[str, Any] | None = None
    is_active: bool | None = None


class SourceRead(IDSchema, TimestampSchema):
    name: str
    display_name: str | None
    description: str | None
    config: dict[str, Any]
    is_active: bool
