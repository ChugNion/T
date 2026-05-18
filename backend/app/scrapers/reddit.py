"""
Reddit scraper — transport-agnostic fetch + normalization.

Ingestion uses :class:`RedditTransport` (JSON or PRAW). Normalizers are unchanged.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.clients.reddit import RedditAPIError, RedditTransport, create_reddit_transport
from app.schemas.reddit import (
    RedditNormalizedComment,
    RedditNormalizedPost,
    RedditSort,
)
from app.scrapers.normalize import normalize_comment, normalize_submission

logger = logging.getLogger(__name__)


class RedditScraper:
    """Orchestrates transport fetch + normalization for one subreddit."""

    def __init__(self, transport: RedditTransport | None = None) -> None:
        self._transport = transport or create_reddit_transport()
        logger.debug("RedditScraper using transport=%s", self._transport.name)

    @property
    def transport_name(self) -> str:
        return self._transport.name

    def fetch_normalized_posts(
        self,
        subreddit: str,
        *,
        limit: int = 25,
        sort: RedditSort = RedditSort.HOT,
        scraped_at: datetime | None = None,
    ) -> list[RedditNormalizedPost]:
        scraped = scraped_at or datetime.now(timezone.utc)
        logger.info(
            "Fetching r/%s sort=%s limit=%s via %s",
            subreddit,
            sort.value,
            limit,
            self._transport.name,
        )
        raw_posts = self._transport.fetch_subreddit_posts(
            subreddit, limit=limit, sort=sort
        )
        processed_at = datetime.now(timezone.utc)
        normalized = [
            normalize_submission(
                raw,
                scraped_at=scraped,
                processed_at=processed_at,
            )
            for raw in raw_posts
        ]
        logger.info("Normalized %s posts from r/%s", len(normalized), subreddit)
        return normalized

    def fetch_normalized_comments(
        self,
        submission_id: str,
        *,
        subreddit: str,
        limit: int = 50,
        scraped_at: datetime | None = None,
    ) -> list[RedditNormalizedComment]:
        scraped = scraped_at or datetime.now(timezone.utc)
        raw_comments = self._transport.fetch_submission_comments(
            submission_id,
            subreddit=subreddit,
            limit=limit,
        )
        processed_at = datetime.now(timezone.utc)
        return [
            normalize_comment(
                raw,
                scraped_at=scraped,
                processed_at=processed_at,
            )
            for raw in raw_comments
        ]


__all__ = ["RedditScraper", "RedditAPIError"]
