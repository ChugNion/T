"""
Reddit-specific DTOs — raw API shape vs normalized internal shape.

Raw schemas are transport-agnostic (PRAW, JSON, future OAuth).
Each ``raw`` dict includes ``transport`` and ``api_payload`` for audit.
Normalized schemas are what persistence & AI pipelines consume (M3B+).
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import Field, field_validator

from app.schemas.common import SchemaBase


class RedditSort(str, Enum):
    HOT = "hot"
    NEW = "new"
    TOP = "top"
    RISING = "rising"


class RedditRawSubmission(SchemaBase):
    """Structured view of a Reddit submission before normalization."""

    id: str
    subreddit: str
    title: str = ""
    selftext: str = ""
    author: str | None = None
    url: str | None = None
    permalink: str | None = None
    score: int = 0
    upvote_ratio: float | None = None
    num_comments: int = 0
    created_utc: float
    is_self: bool = True
    link_flair_text: str | None = None
    over_18: bool = False
    # Full serializable snapshot from PRAW (stored as posts.raw)
    raw: dict[str, Any] = Field(default_factory=dict)


class RedditRawComment(SchemaBase):
    """Structured view of a Reddit comment before normalization."""

    id: str
    post_id: str
    subreddit: str
    body: str = ""
    author: str | None = None
    score: int = 0
    created_utc: float
    parent_id: str | None = None
    is_submitter: bool = False
    raw: dict[str, Any] = Field(default_factory=dict)


class RedditNormalizedPost(SchemaBase):
    """Internal post representation after normalization (not yet persisted)."""

    external_id: str
    subreddit: str
    title: str | None = None
    body: str | None = None
    normalized_text: str
    language: str | None = None
    author: str | None = None
    url: str | None = None
    score: int = 0
    num_comments: int = 0
    engagement_score: float = 0.0
    posted_at: datetime
    scraped_at: datetime
    processed_at: datetime
    raw: dict[str, Any]

    @field_validator("subreddit")
    @classmethod
    def strip_subreddit_prefix(cls, v: str) -> str:
        return v.removeprefix("r/").removeprefix("R/")


class RedditNormalizedComment(SchemaBase):
    """Internal comment representation after normalization."""

    external_id: str
    post_external_id: str
    subreddit: str
    body: str | None = None
    normalized_text: str
    language: str | None = None
    author: str | None = None
    score: int = 0
    posted_at: datetime
    scraped_at: datetime
    processed_at: datetime
    raw: dict[str, Any]
