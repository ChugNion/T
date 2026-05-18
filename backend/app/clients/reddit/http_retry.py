"""Shared HTTP retry + throttle for JSON (and future OAuth) transports."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

import httpx

from app.clients.reddit.exceptions import RedditAPIError

logger = logging.getLogger(__name__)

T = TypeVar("T")


class HttpRetryHandler:
    def __init__(
        self,
        *,
        max_retries: int,
        retry_base_delay: float,
        min_request_interval: float,
    ) -> None:
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._min_request_interval = min_request_interval
        self._last_request_at: float = 0.0

    def throttle(self) -> None:
        if self._min_request_interval <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < self._min_request_interval:
            time.sleep(self._min_request_interval - elapsed)
        self._last_request_at = time.monotonic()

    def call_with_retry(self, operation: str, fn: Callable[[], T]) -> T:
        delay = self._retry_base_delay
        last_error: Exception | None = None

        for attempt in range(1, self._max_retries + 1):
            try:
                self.throttle()
                return fn()
            except httpx.HTTPStatusError as exc:
                last_error = exc
                status = exc.response.status_code
                if status == 429:
                    retry_after = exc.response.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after else delay
                    logger.warning(
                        "Reddit HTTP 429 [%s] attempt %s/%s — sleep %.1fs",
                        operation,
                        attempt,
                        self._max_retries,
                        wait,
                    )
                    time.sleep(wait)
                    delay *= 2
                    continue
                if status >= 500 and attempt < self._max_retries:
                    logger.warning(
                        "Reddit HTTP %s [%s] attempt %s/%s",
                        status,
                        operation,
                        attempt,
                        self._max_retries,
                    )
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise RedditAPIError(
                    f"Reddit HTTP {status}: {operation}",
                    cause=exc,
                ) from exc
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt >= self._max_retries:
                    break
                logger.warning(
                    "Reddit network error [%s] attempt %s/%s: %s",
                    operation,
                    attempt,
                    self._max_retries,
                    exc,
                )
                time.sleep(delay)
                delay *= 2

        raise RedditAPIError(
            f"Reddit request failed after {self._max_retries} attempts: {operation}",
            cause=last_error,
        )
