"""Transport factory selection tests."""

from app.clients.reddit.factory import create_reddit_transport
from app.clients.reddit.json_transport import JsonRedditTransport
from app.clients.reddit.praw_transport import PrawRedditTransport
from app.core.config import Settings


def test_factory_selects_json():
    transport = create_reddit_transport(Settings(reddit_transport="json"))
    assert isinstance(transport, JsonRedditTransport)
    assert transport.name == "json"


def test_factory_selects_praw():
    transport = create_reddit_transport(
        Settings(
            reddit_transport="praw",
            reddit_client_id="id",
            reddit_client_secret="secret",
        )
    )
    assert isinstance(transport, PrawRedditTransport)
    assert transport.name == "praw"
