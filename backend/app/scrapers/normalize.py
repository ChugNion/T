"""
Reddit text normalization — pure functions, no I/O.

Raw payloads stay in `raw` JSONB; derived fields live in normalized_* columns
so embedding/LLM pipelines never mutate source data.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from app.schemas.reddit import (
    RedditNormalizedComment,
    RedditNormalizedPost,
    RedditRawComment,
    RedditRawSubmission,
)

# Minimal markdown / URL cleanup for MVP (not full markdown parser)
_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_MD_URL_RE = re.compile(r"https?://\S+")
_WS_RE = re.compile(r"\s+")


def utc_from_epoch(epoch: float) -> datetime:
    return datetime.fromtimestamp(epoch, tz=timezone.utc)


def clean_text(*parts: str | None) -> str:
    """Collapse title/body into a single cleaned string."""
    combined = " ".join(p.strip() for p in parts if p and p.strip())
    combined = _MD_LINK_RE.sub(r"\1", combined)
    combined = _MD_URL_RE.sub("", combined)
    combined = _WS_RE.sub(" ", combined).strip()
    return combined


def detect_language(text: str) -> str | None:
    """
    Lightweight language hint (no external deps).
    Phase 2: replace with fastText or langdetect for accuracy.
    """
    if not text:
        return None
    ascii_ratio = sum(1 for c in text if ord(c) < 128) / len(text)
    if ascii_ratio > 0.9:
        return "en"
    return "unknown"


def compute_engagement_score(score: int, num_comments: int) -> float:
    """
    Log-scaled engagement metric for ranking posts.
    Bounded roughly 0–10 for typical Reddit scores.
    """
    return round(math.log1p(max(score, 0)) + 0.5 * math.log1p(max(num_comments, 0)), 4)


def normalize_submission(
    raw: RedditRawSubmission,
    *,
    scraped_at: datetime | None = None,
    processed_at: datetime | None = None,
) -> RedditNormalizedPost:
    now = datetime.now(timezone.utc)
    scraped = scraped_at or now
    processed = processed_at or now

    title = raw.title.strip() or None
    body = raw.selftext.strip() or None
    normalized = clean_text(title, body)
    language = detect_language(normalized)

    return RedditNormalizedPost(
        external_id=raw.id,
        subreddit=raw.subreddit,
        title=title,
        body=body,
        normalized_text=normalized,
        language=language,
        author=raw.author,
        url=raw.url or raw.permalink,
        score=raw.score,
        num_comments=raw.num_comments,
        engagement_score=compute_engagement_score(raw.score, raw.num_comments),
        posted_at=utc_from_epoch(raw.created_utc),
        scraped_at=scraped,
        processed_at=processed,
        raw=raw.raw,
    )


def normalize_comment(
    raw: RedditRawComment,
    *,
    scraped_at: datetime | None = None,
    processed_at: datetime | None = None,
) -> RedditNormalizedComment:
    now = datetime.now(timezone.utc)
    scraped = scraped_at or now
    processed = processed_at or now

    body = raw.body.strip() or None
    normalized = clean_text(body)
    language = detect_language(normalized)

    return RedditNormalizedComment(
        external_id=raw.id,
        post_external_id=raw.post_id,
        subreddit=raw.subreddit,
        body=body,
        normalized_text=normalized,
        language=language,
        author=raw.author,
        score=raw.score,
        posted_at=utc_from_epoch(raw.created_utc),
        scraped_at=scraped,
        processed_at=processed,
        raw=raw.raw,
    )
