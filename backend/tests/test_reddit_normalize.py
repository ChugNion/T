"""Unit tests for Reddit normalization — no API or DB."""

from datetime import datetime, timezone

import pytest

from app.schemas.reddit import RedditRawComment, RedditRawSubmission
from app.scrapers.normalize import (
    clean_text,
    compute_engagement_score,
    detect_language,
    normalize_comment,
    normalize_submission,
    utc_from_epoch,
)

FIXED_SCRAPED = datetime(2026, 5, 17, 12, 0, 0, tzinfo=timezone.utc)
FIXED_PROCESSED = datetime(2026, 5, 17, 12, 0, 1, tzinfo=timezone.utc)


@pytest.fixture
def sample_submission() -> RedditRawSubmission:
    return RedditRawSubmission(
        id="abc123",
        subreddit="SaaS",
        title="Struggling with [churn](https://example.com)",
        selftext="We lose customers every month. https://bad-link.com",
        author="founder42",
        url="https://reddit.com/r/SaaS/comments/abc123",
        permalink="https://reddit.com/r/SaaS/comments/abc123/x/",
        score=120,
        upvote_ratio=0.92,
        num_comments=34,
        created_utc=1_700_000_000.0,
        is_self=True,
        raw={"id": "abc123", "source": "praw"},
    )


@pytest.fixture
def sample_comment() -> RedditRawComment:
    return RedditRawComment(
        id="cmt999",
        post_id="abc123",
        subreddit="SaaS",
        body="Same here — analytics are a mess",
        author="user_x",
        score=15,
        created_utc=1_700_000_100.0,
        parent_id="t3_abc123",
        raw={"id": "cmt999"},
    )


def test_clean_text_strips_markdown_and_urls():
    result = clean_text("Hello [world](http://x.com)", "see https://a.com now")
    assert "http" not in result
    assert "world" in result
    assert "Hello" in result


def test_detect_language_english():
    assert detect_language("This is a normal English sentence about SaaS.") == "en"


def test_detect_language_unknown_for_non_ascii_heavy():
    assert detect_language("こんにちは世界") == "unknown"


def test_compute_engagement_score_monotonic():
    low = compute_engagement_score(1, 0)
    high = compute_engagement_score(500, 100)
    assert high > low


def test_utc_from_epoch_timezone_aware():
    dt = utc_from_epoch(1_700_000_000.0)
    assert dt.tzinfo is not None


def test_normalize_submission_fields(sample_submission):
    result = normalize_submission(
        sample_submission,
        scraped_at=FIXED_SCRAPED,
        processed_at=FIXED_PROCESSED,
    )

    assert result.external_id == "abc123"
    assert result.subreddit == "SaaS"
    assert result.title == sample_submission.title
    assert result.body == sample_submission.selftext
    assert "churn" in result.normalized_text
    assert "https://" not in result.normalized_text
    assert result.language == "en"
    assert result.score == 120
    assert result.num_comments == 34
    assert result.engagement_score > 0
    assert result.posted_at == utc_from_epoch(1_700_000_000.0)
    assert result.scraped_at == FIXED_SCRAPED
    assert result.processed_at == FIXED_PROCESSED
    # Raw payload preserved verbatim for audit
    assert result.raw == sample_submission.raw


def test_normalize_submission_preserves_raw_independent_of_normalized_text(
    sample_submission,
):
    sample_submission.raw["selftext"] = "ORIGINAL_UNTOUCHED"
    result = normalize_submission(sample_submission)
    assert result.raw["selftext"] == "ORIGINAL_UNTOUCHED"
    # normalized_text is derived; raw dict must not be mutated
    assert sample_submission.raw["selftext"] == "ORIGINAL_UNTOUCHED"


def test_normalize_comment_fields(sample_comment):
    result = normalize_comment(
        sample_comment,
        scraped_at=FIXED_SCRAPED,
        processed_at=FIXED_PROCESSED,
    )

    assert result.external_id == "cmt999"
    assert result.post_external_id == "abc123"
    assert result.normalized_text
    assert result.language == "en"
    assert not hasattr(result, "engagement_score")
    assert result.scraped_at == FIXED_SCRAPED
    assert result.raw == sample_comment.raw


def test_normalize_empty_body():
    raw = RedditRawSubmission(
        id="empty1",
        subreddit="test",
        title="Title only",
        selftext="",
        created_utc=1_700_000_000.0,
        raw={"id": "empty1"},
    )
    result = normalize_submission(raw)
    assert result.normalized_text == "Title only"
    assert result.body is None
