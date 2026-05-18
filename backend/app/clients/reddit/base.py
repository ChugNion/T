"""
Reddit transport interface — decouples ingestion from PRAW/HTTP implementation.

All transports must return shared raw DTOs (RedditRawSubmission / RedditRawComment)
so downstream normalizers remain unchanged.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.reddit import RedditRawComment, RedditRawSubmission, RedditSort


class RedditTransport(ABC):
    """Abstract transport for fetching Reddit listings and comments."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Transport identifier: ``json``, ``praw``, ``oauth`` (future)."""

    @abstractmethod
    def fetch_subreddit_posts(
        self,
        subreddit: str,
        *,
        limit: int = 25,
        sort: RedditSort = RedditSort.HOT,
    ) -> list[RedditRawSubmission]:
        """Fetch submissions from a subreddit listing."""

    @abstractmethod
    def fetch_submission_comments(
        self,
        submission_id: str,
        *,
        subreddit: str,
        limit: int = 50,
    ) -> list[RedditRawComment]:
        """Fetch comments for a submission (top-level for MVP)."""
