"""
Public Reddit .json endpoint transport (unauthenticated).

Endpoints:
  GET /r/{subreddit}/{sort}.json
  GET /r/{subreddit}/comments/{id}.json

Rate limits are stricter than OAuth (~10 req/min per IP) — use throttle settings.
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urljoin

import httpx

from app.clients.reddit.base import RedditTransport
from app.clients.reddit.exceptions import RedditAPIError
from app.clients.reddit.http_retry import HttpRetryHandler
from app.clients.reddit.parsers import (
    comment_dict_from_api_data,
    raw_comment_from_dict,
    raw_submission_from_dict,
    submission_dict_from_api_data,
)
from app.core.config import Settings, get_settings
from app.schemas.reddit import RedditRawComment, RedditRawSubmission, RedditSort

logger = logging.getLogger(__name__)

TRANSPORT_NAME = "json"
MAX_PAGE_SIZE = 100


class JsonRedditTransport(RedditTransport):
    """Fetch listings via Reddit's public JSON endpoints (httpx)."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        user_agent: str | None = None,
        max_retries: int | None = None,
        retry_base_delay: float | None = None,
        min_request_interval: float | None = None,
        timeout: float | None = None,
        settings: Settings | None = None,
    ) -> None:
        s = settings or get_settings()
        self._base_url = (base_url or s.reddit_json_base_url).rstrip("/") + "/"
        self._user_agent = user_agent or s.reddit_user_agent
        self._timeout = timeout if timeout is not None else s.reddit_json_timeout
        self._retry = HttpRetryHandler(
            max_retries=max_retries if max_retries is not None else s.reddit_max_retries,
            retry_base_delay=(
                retry_base_delay
                if retry_base_delay is not None
                else s.reddit_retry_base_delay
            ),
            min_request_interval=(
                min_request_interval
                if min_request_interval is not None
                else s.reddit_json_min_request_interval
            ),
        )
        logger.info("JsonRedditTransport initialized base_url=%s", self._base_url)

    @property
    def name(self) -> str:
        return TRANSPORT_NAME

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self._user_agent,
            "Accept": "application/json",
        }

    def _get_json(self, path: str, *, params: dict[str, Any] | None = None) -> Any:
        url = urljoin(self._base_url, path.lstrip("/"))

        def _request() -> Any:
            with httpx.Client(
                timeout=self._timeout,
                headers=self._headers(),
                follow_redirects=True,
            ) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                return response.json()

        return self._retry.call_with_retry(f"GET {path}", _request)

    def fetch_subreddit_posts(
        self,
        subreddit: str,
        *,
        limit: int = 25,
        sort: RedditSort = RedditSort.HOT,
    ) -> list[RedditRawSubmission]:
        sub = subreddit.removeprefix("r/").removeprefix("R/")
        path = f"r/{sub}/{sort.value}.json"
        params: dict[str, Any] = {"limit": min(limit, MAX_PAGE_SIZE), "raw_json": 1}
        payload = self._get_json(path, params=params)

        children = payload.get("data", {}).get("children", [])
        results: list[RedditRawSubmission] = []
        for child in children:
            if child.get("kind") != "t3":
                continue
            data = child.get("data") or {}
            canonical = submission_dict_from_api_data(data, transport=TRANSPORT_NAME)
            results.append(raw_submission_from_dict(canonical))
            if len(results) >= limit:
                break

        return results

    def fetch_submission_comments(
        self,
        submission_id: str,
        *,
        subreddit: str,
        limit: int = 50,
    ) -> list[RedditRawComment]:
        sub = subreddit.removeprefix("r/").removeprefix("R/")
        path = f"r/{sub}/comments/{submission_id}.json"
        params = {"limit": min(limit, MAX_PAGE_SIZE), "raw_json": 1}
        payload = self._get_json(path, params=params)

        if not isinstance(payload, list) or len(payload) < 2:
            raise RedditAPIError(
                f"Unexpected comment listing shape for submission {submission_id}"
            )

        comment_listing = payload[1]
        children = comment_listing.get("data", {}).get("children", [])
        results: list[RedditRawComment] = []

        for child in children:
            if child.get("kind") != "t1":
                continue
            data = child.get("data") or {}
            if data.get("body") in (None, "[deleted]", "[removed]"):
                continue
            canonical = comment_dict_from_api_data(
                data,
                post_id=submission_id,
                subreddit=sub,
                transport=TRANSPORT_NAME,
            )
            results.append(raw_comment_from_dict(canonical))
            if len(results) >= limit:
                break

        return results
