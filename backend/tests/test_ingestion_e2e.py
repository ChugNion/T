"""End-to-end ingestion tests — mocked transport, real PostgreSQL."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.clients.reddit.base import RedditTransport
from app.models.scrape_job import ScrapeJobStatus
from app.repositories import CommentRepository, PostRepository, SourceRepository
from app.schemas.reddit import RedditRawComment, RedditRawSubmission
from app.scrapers.reddit import RedditScraper
from app.services.reddit_ingestion import RedditIngestionService
from tests.conftest_db import setup_test_db, teardown_test_db

pytestmark = pytest.mark.integration

FIXED_TIME = datetime(2026, 5, 17, 14, 0, 0, tzinfo=timezone.utc)


class MockTransport(RedditTransport):
    """In-memory transport for deterministic E2E tests."""

    def __init__(self) -> None:
        self.posts_by_sub: dict[str, list[RedditRawSubmission]] = {}
        self.comments_by_post: dict[str, list[RedditRawComment]] = {}

    @property
    def name(self) -> str:
        return "mock"

    def set_listing(self, subreddit: str, submissions: list[RedditRawSubmission]) -> None:
        self.posts_by_sub[subreddit] = submissions

    def set_comments(self, post_id: str, comments: list[RedditRawComment]) -> None:
        self.comments_by_post[post_id] = comments

    def fetch_subreddit_posts(self, subreddit, *, limit=25, sort=None):
        return self.posts_by_sub.get(subreddit, [])[:limit]

    def fetch_submission_comments(self, submission_id, *, subreddit, limit=50):
        return self.comments_by_post.get(submission_id, [])[:limit]


def _raw_submission(post_id: str, *, score: int = 10, title: str = "Test post") -> RedditRawSubmission:
    return RedditRawSubmission(
        id=post_id,
        subreddit="SaaS",
        title=title,
        selftext="Body text",
        author="user1",
        created_utc=FIXED_TIME.timestamp(),
        score=score,
        num_comments=2,
        raw={"id": post_id, "transport": "mock", "score": score},
    )


async def _test_ingestion_persists_and_dedupes() -> None:
    await setup_test_db()
    suffix = uuid4().hex[:8]
    post_id = f"p_{suffix}"
    comment_id = f"c_{suffix}"

    transport = MockTransport()
    transport.set_listing("SaaS", [_raw_submission(post_id, score=10)])
    transport.set_comments(
        post_id,
        [
            RedditRawComment(
                id=comment_id,
                post_id=post_id,
                subreddit="SaaS",
                body="A comment",
                author="user2",
                score=5,
                created_utc=FIXED_TIME.timestamp(),
                raw={"id": comment_id},
            )
        ],
    )
    scraper = RedditScraper(transport=transport)

    try:
        from app.db.session import _session_factory

        assert _session_factory is not None

        # First ingest — creates
        async with _session_factory() as session:
            service = RedditIngestionService(session, scraper=scraper)
            result1 = await service.ingest_subreddit("SaaS", limit=10, fetch_comments=True)
            assert result1.status == ScrapeJobStatus.DONE.value
            assert result1.stats.posts_created == 1
            assert result1.stats.comments_created == 1
            assert result1.stats.posts_updated == 0

        # Second ingest — same external ids, higher score
        transport.set_listing("SaaS", [_raw_submission(post_id, score=99)])
        async with _session_factory() as session:
            sources = SourceRepository(session)
            source = await sources.get_by_name("reddit")
            assert source is not None
            posts = PostRepository(session)
            row = await posts.get_by_external_id(source.id, post_id)
            assert row is not None
            assert row.score == 10

            service = RedditIngestionService(session, scraper=scraper)
            result2 = await service.ingest_subreddit("SaaS", limit=10, fetch_comments=True)
            assert result2.stats.posts_created == 0
            assert result2.stats.posts_updated == 1
            assert result2.stats.comments_updated == 1

            row2 = await posts.get_by_external_id(source.id, post_id)
            assert row2 is not None
            assert row2.id == row.id
            assert row2.score == 99
            assert row2.raw is not None
            assert row2.raw.get("transport") == "mock"
            assert row2.normalized_text is not None

            comments = CommentRepository(session)
            comment_rows = await comments.list_by_post(row2.id)
            assert len(comment_rows) == 1
            assert comment_rows[0].external_id == comment_id
    finally:
        await teardown_test_db()


async def _test_ingestion_rollback_on_failure() -> None:
    await setup_test_db()
    try:
        from app.db.session import _session_factory

        scraper = MagicMock()
        scraper.transport_name = "mock"
        scraper.fetch_normalized_posts.side_effect = RuntimeError("network down")

        assert _session_factory is not None
        async with _session_factory() as session:
            sources = SourceRepository(session)
            source = await sources.get_by_name("reddit")
            assert source is not None
            posts_before = await PostRepository(session).list_by_subreddit("SaaS", limit=100)

            service = RedditIngestionService(session, scraper=scraper)
            with pytest.raises(Exception):
                await service.ingest_subreddit("SaaS", limit=5, fetch_comments=False)

        async with _session_factory() as session:
            posts_after = await PostRepository(session).list_by_subreddit("SaaS", limit=100)
            assert len(posts_after) == len(posts_before)
    finally:
        await teardown_test_db()


def test_ingestion_persists_and_dedupes():
    asyncio.run(_test_ingestion_persists_and_dedupes())


def test_ingestion_rollback_on_failure():
    asyncio.run(_test_ingestion_rollback_on_failure())
