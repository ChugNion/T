"""PRAW transport unit tests — mocked SDK, no live API."""

from unittest.mock import MagicMock, patch

import pytest

from app.clients.reddit.exceptions import RedditAPIError
from app.clients.reddit.praw_transport import PrawRedditTransport, RedditCredentials
from app.schemas.reddit import RedditSort


@pytest.fixture
def credentials():
    return RedditCredentials(
        client_id="test_id",
        client_secret="test_secret",
        user_agent="test/1.0",
    )


def _mock_submission(**overrides):
    sub = MagicMock()
    sub.id = overrides.get("id", "sub1")
    sub.subreddit.display_name = overrides.get("subreddit", "SaaS")
    sub.title = overrides.get("title", "Test title")
    sub.selftext = overrides.get("selftext", "Body")
    sub.author = overrides.get("author", "user1")
    sub.url = "https://reddit.com/x"
    sub.permalink = "/r/SaaS/comments/sub1/x/"
    sub.score = 10
    sub.upvote_ratio = 0.9
    sub.num_comments = 2
    sub.created_utc = 1_700_000_000.0
    sub.is_self = True
    sub.link_flair_text = None
    sub.over_18 = False
    return sub


@patch("app.clients.reddit.praw_transport.praw.Reddit")
def test_praw_transport_fetch_posts(mock_reddit_cls, credentials):
    mock_sub = _mock_submission()
    mock_reddit_cls.return_value.subreddit.return_value.hot.return_value = [mock_sub]

    transport = PrawRedditTransport(credentials, min_request_interval=0)
    posts = transport.fetch_subreddit_posts("SaaS", limit=1, sort=RedditSort.HOT)

    assert len(posts) == 1
    assert posts[0].id == "sub1"
    assert posts[0].raw["transport"] == "praw"
    assert posts[0].raw["api_payload"]["id"] == "sub1"
    assert transport.name == "praw"


def test_missing_credentials_raises():
    from app.core.config import Settings

    with pytest.raises(RedditAPIError, match="credentials missing"):
        RedditCredentials.from_settings(
            Settings(reddit_client_id="", reddit_client_secret="")
        )
