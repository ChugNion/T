"""
Backward-compatible facade — delegates to RedditTransport.

Prefer: ``from app.clients.reddit import create_reddit_transport``.
"""

from __future__ import annotations

from app.clients.reddit import (
    RedditAPIError,
    RedditCredentials,
    RedditTransport,
    create_reddit_transport,
)
from app.clients.reddit.praw_transport import PrawRedditTransport
from app.schemas.reddit import RedditRawComment, RedditRawSubmission, RedditSort


class RedditClient:
    """
    Legacy wrapper around a :class:`RedditTransport`.

    New code should inject ``RedditTransport`` from :func:`create_reddit_transport`.
    """

    def __init__(
        self,
        credentials: RedditCredentials | None = None,
        *,
        transport: RedditTransport | None = None,
        **kwargs,
    ) -> None:
        if transport is not None:
            self._transport = transport
        elif credentials is not None:
            self._transport = PrawRedditTransport(credentials, **kwargs)
        else:
            self._transport = create_reddit_transport()

    def fetch_subreddit_posts(
        self,
        subreddit: str,
        *,
        limit: int = 25,
        sort: RedditSort = RedditSort.HOT,
    ) -> list[RedditRawSubmission]:
        return self._transport.fetch_subreddit_posts(
            subreddit, limit=limit, sort=sort
        )

    def fetch_submission_comments(
        self,
        submission_id: str,
        *,
        subreddit: str,
        limit: int = 50,
    ) -> list[RedditRawComment]:
        return self._transport.fetch_submission_comments(
            submission_id, subreddit=subreddit, limit=limit
        )


__all__ = [
    "RedditClient",
    "RedditAPIError",
    "RedditCredentials",
    "create_reddit_transport",
]
