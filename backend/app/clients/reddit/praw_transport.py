"""
PRAW transport adapter — OAuth-backed official API via PRAW SDK.

Use when REDDIT_TRANSPORT=praw and credentials are configured.
Higher rate limits than public JSON; required for some private endpoints later.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Callable, TypeVar

import praw
from praw.models import Comment as PrawComment
from praw.models import Submission as PrawSubmission
from prawcore.exceptions import PrawcoreException, RequestException, TooManyRequests

from app.clients.reddit.base import RedditTransport
from app.clients.reddit.exceptions import RedditAPIError
from app.clients.reddit.parsers import (
    comment_dict_from_api_data,
    raw_comment_from_dict,
    raw_submission_from_dict,
    submission_dict_from_api_data,
)
from app.core.config import Settings, get_settings
from app.schemas.reddit import RedditRawComment, RedditRawSubmission, RedditSort

logger = logging.getLogger(__name__)

TRANSPORT_NAME = "praw"
T = TypeVar("T")


@dataclass(frozen=True)
class RedditCredentials:
    client_id: str
    client_secret: str
    user_agent: str

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> RedditCredentials:
        s = settings or get_settings()
        if not s.reddit_client_id or not s.reddit_client_secret:
            raise RedditAPIError(
                "Reddit credentials missing. Set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET."
            )
        return cls(
            client_id=s.reddit_client_id,
            client_secret=s.reddit_client_secret,
            user_agent=s.reddit_user_agent,
        )


def _praw_submission_to_api_data(submission: PrawSubmission) -> dict[str, Any]:
    """Shape PRAW submission like Reddit API ``data`` object for shared parsers."""
    return {
        "id": submission.id,
        "subreddit": submission.subreddit.display_name,
        "title": submission.title,
        "selftext": submission.selftext,
        "author": str(submission.author) if submission.author else None,
        "url": submission.url,
        "permalink": submission.permalink,
        "score": submission.score,
        "upvote_ratio": submission.upvote_ratio,
        "num_comments": submission.num_comments,
        "created_utc": submission.created_utc,
        "is_self": submission.is_self,
        "link_flair_text": submission.link_flair_text,
        "over_18": submission.over_18,
    }


def _praw_comment_to_api_data(comment: PrawComment) -> dict[str, Any]:
    return {
        "id": comment.id,
        "body": comment.body,
        "author": str(comment.author) if comment.author else None,
        "score": comment.score,
        "created_utc": comment.created_utc,
        "parent_id": comment.parent_id,
        "is_submitter": comment.is_submitter,
    }


class PrawRedditTransport(RedditTransport):
    """PRAW-backed transport implementing RedditTransport."""

    def __init__(
        self,
        credentials: RedditCredentials | None = None,
        *,
        max_retries: int | None = None,
        retry_base_delay: float | None = None,
        min_request_interval: float | None = None,
        settings: Settings | None = None,
    ) -> None:
        s = settings or get_settings()
        creds = credentials or RedditCredentials.from_settings(s)
        self._max_retries = max_retries if max_retries is not None else s.reddit_max_retries
        self._retry_base_delay = (
            retry_base_delay
            if retry_base_delay is not None
            else s.reddit_retry_base_delay
        )
        self._min_request_interval = (
            min_request_interval
            if min_request_interval is not None
            else s.reddit_min_request_interval
        )
        self._last_request_at: float = 0.0

        self._reddit = praw.Reddit(
            client_id=creds.client_id,
            client_secret=creds.client_secret,
            user_agent=creds.user_agent,
            check_for_async=False,
        )
        logger.info("PrawRedditTransport initialized")

    @property
    def name(self) -> str:
        return TRANSPORT_NAME

    def _throttle(self) -> None:
        if self._min_request_interval <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self._min_request_interval:
            time.sleep(self._min_request_interval - elapsed)
        self._last_request_at = time.monotonic()

    def _call_with_retry(self, operation: str, fn: Callable[[], T]) -> T:
        delay = self._retry_base_delay
        last_error: Exception | None = None

        for attempt in range(1, self._max_retries + 1):
            try:
                self._throttle()
                return fn()
            except TooManyRequests as exc:
                last_error = exc
                wait = max(delay, float(getattr(exc, "sleep_time", None) or delay))
                logger.warning(
                    "PRAW rate limit [%s] attempt %s/%s — sleep %.1fs",
                    operation,
                    attempt,
                    self._max_retries,
                    wait,
                )
                time.sleep(wait)
                delay *= 2
            except (RequestException, PrawcoreException) as exc:
                last_error = exc
                if attempt >= self._max_retries:
                    break
                logger.warning(
                    "PRAW error [%s] attempt %s/%s: %s",
                    operation,
                    attempt,
                    self._max_retries,
                    exc,
                )
                time.sleep(delay)
                delay *= 2

        raise RedditAPIError(
            f"PRAW failed after {self._max_retries} attempts: {operation}",
            cause=last_error,
        )

    def fetch_subreddit_posts(
        self,
        subreddit: str,
        *,
        limit: int = 25,
        sort: RedditSort = RedditSort.HOT,
    ) -> list[RedditRawSubmission]:
        def _fetch() -> list[RedditRawSubmission]:
            sub = self._reddit.subreddit(subreddit)
            listing = {
                RedditSort.HOT: sub.hot,
                RedditSort.NEW: sub.new,
                RedditSort.TOP: sub.top,
                RedditSort.RISING: sub.rising,
            }[sort]
            results: list[RedditRawSubmission] = []
            for submission in listing(limit=limit):
                api_data = _praw_submission_to_api_data(submission)
                canonical = submission_dict_from_api_data(
                    api_data, transport=TRANSPORT_NAME
                )
                results.append(raw_submission_from_dict(canonical))
            return results

        return self._call_with_retry(f"fetch_subreddit_posts:{subreddit}", _fetch)

    def fetch_submission_comments(
        self,
        submission_id: str,
        *,
        subreddit: str,
        limit: int = 50,
    ) -> list[RedditRawComment]:
        def _fetch() -> list[RedditRawComment]:
            submission = self._reddit.submission(id=submission_id)
            submission.comments.replace_more(limit=0)
            sub_name = subreddit.removeprefix("r/").removeprefix("R/")
            results: list[RedditRawComment] = []
            for comment in submission.comments[:limit]:
                if not hasattr(comment, "body"):
                    continue
                api_data = _praw_comment_to_api_data(comment)
                canonical = comment_dict_from_api_data(
                    api_data,
                    post_id=submission_id,
                    subreddit=sub_name,
                    transport=TRANSPORT_NAME,
                )
                results.append(raw_comment_from_dict(canonical))
            return results

        return self._call_with_retry(
            f"fetch_submission_comments:{submission_id}", _fetch
        )
