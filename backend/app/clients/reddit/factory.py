"""Transport factory — select implementation via configuration."""

from __future__ import annotations

import logging

from app.clients.reddit.base import RedditTransport
from app.clients.reddit.exceptions import RedditAPIError
from app.clients.reddit.json_transport import JsonRedditTransport
from app.clients.reddit.praw_transport import PrawRedditTransport
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def create_reddit_transport(settings: Settings | None = None) -> RedditTransport:
    """
    Build Reddit transport from ``REDDIT_TRANSPORT`` env var.

    - ``json`` (default): public .json endpoints, no OAuth required
    - ``praw``: OAuth via PRAW (requires client id/secret)
    """
    s = settings or get_settings()
    mode = s.reddit_transport.lower().strip()

    if mode == "json":
        transport: RedditTransport = JsonRedditTransport(settings=s)
    elif mode == "praw":
        transport = PrawRedditTransport(settings=s)
    else:
        raise RedditAPIError(
            f"Unknown REDDIT_TRANSPORT={s.reddit_transport!r}. Use 'json' or 'praw'."
        )

    logger.info("Reddit transport selected: %s", transport.name)
    return transport
