"""JSON transport unit tests — mocked httpx, no live API."""

from unittest.mock import MagicMock, patch

from app.clients.reddit.json_transport import JsonRedditTransport
from app.schemas.reddit import RedditSort


SAMPLE_LISTING = {
    "data": {
        "children": [
            {
                "kind": "t3",
                "data": {
                    "id": "abc123",
                    "subreddit": "SaaS",
                    "title": "Hello world",
                    "selftext": "Details here",
                    "author": "user1",
                    "url": "https://reddit.com",
                    "permalink": "/r/SaaS/comments/abc123/x/",
                    "score": 42,
                    "upvote_ratio": 0.9,
                    "num_comments": 5,
                    "created_utc": 1_700_000_000.0,
                    "is_self": True,
                    "over_18": False,
                },
            }
        ]
    }
}

SAMPLE_COMMENTS = [
    {"data": {"children": []}},
    {
        "data": {
            "children": [
                {
                    "kind": "t1",
                    "data": {
                        "id": "cmt1",
                        "body": "Great post",
                        "author": "user2",
                        "score": 3,
                        "created_utc": 1_700_000_100.0,
                        "parent_id": "t3_abc123",
                        "is_submitter": False,
                    },
                }
            ]
        }
    },
]


@patch("app.clients.reddit.json_transport.httpx.Client")
def test_json_transport_fetch_posts(mock_client_cls):
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_LISTING
    mock_response.raise_for_status = MagicMock()
    mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_response

    transport = JsonRedditTransport(
        user_agent="test/1.0",
        min_request_interval=0,
        max_retries=1,
    )
    posts = transport.fetch_subreddit_posts("SaaS", limit=5, sort=RedditSort.HOT)

    assert len(posts) == 1
    assert posts[0].id == "abc123"
    assert posts[0].raw["transport"] == "json"
    assert posts[0].raw["api_payload"]["title"] == "Hello world"
    assert transport.name == "json"


@patch("app.clients.reddit.json_transport.httpx.Client")
def test_json_transport_fetch_comments(mock_client_cls):
    mock_response = MagicMock()
    mock_response.json.return_value = SAMPLE_COMMENTS
    mock_response.raise_for_status = MagicMock()
    mock_client_cls.return_value.__enter__.return_value.get.return_value = mock_response

    transport = JsonRedditTransport(user_agent="test/1.0", min_request_interval=0)
    comments = transport.fetch_submission_comments(
        "abc123", subreddit="SaaS", limit=10
    )

    assert len(comments) == 1
    assert comments[0].id == "cmt1"
    assert comments[0].post_id == "abc123"
    assert comments[0].raw["transport"] == "json"
