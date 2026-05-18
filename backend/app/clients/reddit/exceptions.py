"""Reddit ingestion errors — transport-agnostic."""


class RedditAPIError(Exception):
    """Non-retryable or exhausted-retry Reddit fetch failure."""

    def __init__(self, message: str, *, cause: Exception | None = None) -> None:
        super().__init__(message)
        self.cause = cause
