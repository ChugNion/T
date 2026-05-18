"""CRUD smoke tests — require PostgreSQL (docker compose up -d postgres)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.models.scrape_job import ScrapeJobStatus
from app.repositories import (
    CommentRepository,
    OpportunityRepository,
    PainPointRepository,
    PostRepository,
    ScrapeJobRepository,
    SourceRepository,
)
from app.schemas.comment import CommentCreate
from app.schemas.opportunity import OpportunityCreate
from app.schemas.pain_point import PainPointCreate, PainPointUpdate
from app.schemas.post import PostCreate
from app.schemas.scrape_job import ScrapeJobCreate, ScrapeJobUpdate
from app.schemas.source import SourceCreate
from tests.conftest_db import setup_test_db, teardown_test_db

pytestmark = pytest.mark.integration


async def _with_session():
    from app.db.session import _session_factory

    assert _session_factory is not None
    async with _session_factory() as session:
        yield session


async def _test_source_crud() -> None:
    await setup_test_db()
    try:
        async for session in _with_session():
            repo = SourceRepository(session)
            name = f"test_source_{uuid4().hex[:8]}"
            created = await repo.create(
                SourceCreate(name=name, display_name="Test", config={"k": "v"})
            )
            await session.commit()
            found = await repo.get_by_name(name)
            assert found is not None
            assert found.id == created.id
            await repo.delete(created.id)
            await session.commit()
            assert await repo.get_by_id(created.id) is None
    finally:
        await teardown_test_db()


async def _test_full_ingestion_chain_crud() -> None:
    await setup_test_db()
    try:
        async for session in _with_session():
            suffix = uuid4().hex[:8]
            now = datetime.now(timezone.utc)

            source_repo = SourceRepository(session)
            source = await source_repo.create(
                SourceCreate(name=f"reddit_test_{suffix}", display_name="Reddit Test")
            )

            job_repo = ScrapeJobRepository(session)
            job = await job_repo.create(
                ScrapeJobCreate(
                    source_id=source.id,
                    subreddit="SaaS",
                    status=ScrapeJobStatus.RUNNING,
                )
            )
            await job_repo.update(
                job.id,
                ScrapeJobUpdate(
                    status=ScrapeJobStatus.DONE,
                    posts_fetched=1,
                    finished_at=now,
                ),
            )

            post_repo = PostRepository(session)
            post = await post_repo.create(
                PostCreate(
                    source_id=source.id,
                    scrape_job_id=job.id,
                    external_id=f"post_{suffix}",
                    subreddit="SaaS",
                    title="Need better analytics",
                    body="Our team struggles with churn metrics",
                    scraped_at=now,
                    score=42,
                )
            )

            comment_repo = CommentRepository(session)
            comment = await comment_repo.create(
                CommentCreate(
                    post_id=post.id,
                    external_id=f"comment_{suffix}",
                    body="+1 we have the same problem",
                    score=5,
                )
            )

            pain_repo = PainPointRepository(session)
            pain = await pain_repo.create(
                PainPointCreate(
                    label="Poor churn analytics",
                    description="Teams cannot track churn effectively",
                    subreddit="SaaS",
                    severity_score=0.8,
                    evidence_post_ids=[post.id],
                )
            )
            await pain_repo.update(
                pain.id, PainPointUpdate(mention_count=3, last_seen_at=now)
            )

            opp_repo = OpportunityRepository(session)
            opp = await opp_repo.create(
                OpportunityCreate(
                    pain_point_id=pain.id,
                    title="ChurnRadar for SaaS",
                    pitch="Simple churn dashboard for small SaaS teams",
                    overall_score=8.5,
                )
            )
            await session.commit()

            assert await post_repo.get_by_external_id(source.id, f"post_{suffix}") is not None
            assert len(await comment_repo.list_by_post(post.id)) >= 1
            assert len(await pain_repo.list_by_subreddit("SaaS")) >= 1
            assert len(await opp_repo.list_by_pain_point(pain.id)) == 1

            await opp_repo.delete(opp.id)
            await pain_repo.delete(pain.id)
            await comment_repo.delete(comment.id)
            await post_repo.delete(post.id)
            await job_repo.delete(job.id)
            await source_repo.delete(source.id)
            await session.commit()
    finally:
        await teardown_test_db()


def test_source_crud():
    asyncio.run(_test_source_crud())


def test_full_ingestion_chain_crud():
    asyncio.run(_test_full_ingestion_chain_crud())
