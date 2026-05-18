"""RedditScraper uses injected transport without normalizer changes."""

from datetime import datetime, timezone
from unittest.mock import MagicMock

from app.schemas.reddit import RedditRawSubmission, RedditSort
from app.scrapers.reddit import RedditScraper


def test_scraper_delegates_to_transport():
    mock_transport = MagicMock()
    mock_transport.name = "json"
    mock_transport.fetch_subreddit_posts.return_value = [
        RedditRawSubmission(
            id="x1",
            subreddit="SaaS",
            title="T",
            selftext="B",
            created_utc=1_700_000_000.0,
            raw={"id": "x1", "transport": "json"},
        )
    ]

    scraper = RedditScraper(transport=mock_transport)
    scraped = datetime(2026, 5, 17, tzinfo=timezone.utc)
    result = scraper.fetch_normalized_posts(
        "SaaS", limit=1, sort=RedditSort.HOT, scraped_at=scraped
    )

    mock_transport.fetch_subreddit_posts.assert_called_once()
    assert len(result) == 1
    assert result[0].external_id == "x1"
    assert "T" in result[0].normalized_text
    assert scraper.transport_name == "json"
