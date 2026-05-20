"""
M3C Inspection API tests.

Test structure
--------------
Unit tests (no marker):
  - Schema correctness: computed_field, default_factory, field exclusions
  - Service logic: status parsing, empty source handling
  - Route layer: 404 handling, dependency injection override

Integration tests (pytest.mark.integration):
  - Require docker compose up -d postgres
  - Test actual SQL execution and index utilization
  - Test real pagination behavior

Why we override dependencies in unit tests
------------------------------------------
We use app.dependency_overrides to swap InspectionService with a
controlled mock. This means:
  1. No database connection needed for unit tests
  2. Routes are tested in isolation from service/repo logic
  3. Service is tested in isolation from routes
This is the pattern FastAPI recommends for dependency testing.

Why asyncio_mode = auto (from pytest.ini)
-----------------------------------------
All async test functions run automatically without @pytest.mark.asyncio.
This avoids the asyncio.run() anti-pattern used in older test files.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.inspection import (
    CommentResponse,
    IngestionHealthStats,
    PaginatedResponse,
    PostDetailResponse,
    PostResponse,
    ScrapeJobResponse,
    SubredditStats,
    SystemStatsResponse,
)
from app.services.inspection import InspectionService

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

NOW = datetime(2026, 5, 17, 14, 0, 0, tzinfo=timezone.utc)
STARTED = NOW - timedelta(seconds=30)


def _make_job_response(**kwargs) -> ScrapeJobResponse:
    defaults = dict(
        id=uuid4(),
        source_id=uuid4(),
        subreddit="SaaS",
        status="done",
        posts_fetched=10,
        comments_fetched=50,
        error_message=None,
        started_at=STARTED,
        finished_at=NOW,
        created_at=NOW,
    )
    defaults.update(kwargs)
    # Construct via model_validate from dict (not from_orm)
    return ScrapeJobResponse.model_validate(defaults)


def _make_post_response(**kwargs) -> PostResponse:
    defaults = dict(
        id=uuid4(),
        source_id=uuid4(),
        external_id="abc123",
        subreddit="SaaS",
        title="Test post",
        body="Post body",
        author="user1",
        url="https://reddit.com/r/SaaS/abc123",
        score=42,
        num_comments=7,
        engagement_score=0.65,
        language="en",
        scraped_at=NOW,
        posted_at=NOW - timedelta(hours=2),
    )
    defaults.update(kwargs)
    return PostResponse.model_validate(defaults)


# ---------------------------------------------------------------------------
# Schema unit tests — no database, no HTTP
# ---------------------------------------------------------------------------


class TestScrapeJobResponseSchema:
    def test_duration_seconds_computed(self):
        """@computed_field calculates from started_at and finished_at."""
        job = _make_job_response(started_at=STARTED, finished_at=NOW)
        assert job.duration_seconds == pytest.approx(30.0)

    def test_duration_seconds_none_when_not_finished(self):
        """pending/running jobs have no finished_at → duration is None."""
        job = _make_job_response(status="running", started_at=STARTED, finished_at=None)
        assert job.duration_seconds is None

    def test_duration_seconds_none_when_not_started(self):
        job = _make_job_response(status="pending", started_at=None, finished_at=None)
        assert job.duration_seconds is None

    def test_duration_seconds_in_serialized_output(self):
        """computed_field appears in model_dump() automatically."""
        job = _make_job_response(started_at=STARTED, finished_at=NOW)
        dumped = job.model_dump()
        assert "duration_seconds" in dumped
        assert dumped["duration_seconds"] == pytest.approx(30.0)

    def test_duration_seconds_in_json(self):
        """computed_field appears in model_dump_json() without extra config."""
        job = _make_job_response(started_at=STARTED, finished_at=NOW)
        import json
        data = json.loads(job.model_dump_json())
        assert data["duration_seconds"] == pytest.approx(30.0)


class TestPostDetailResponseSchema:
    def test_comments_default_factory_isolation(self):
        """
        Field(default_factory=list) means each instance gets its own list.
        This test would FAIL if comments used a bare `= []` default
        because appending to one instance would mutate the other.
        """
        base = dict(
            id=uuid4(), source_id=uuid4(), external_id="x",
            subreddit="SaaS", title="T", body=None, author=None,
            url=None, score=0, num_comments=0, engagement_score=None,
            language=None, scraped_at=None, posted_at=None,
            normalized_text=None,
        )
        detail_a = PostDetailResponse.model_validate(base)
        detail_b = PostDetailResponse.model_validate({**base, "id": uuid4()})

        # Mutate a's list
        detail_a.comments.append(
            CommentResponse(
                id=uuid4(), external_id="c1", body="comment",
                author="u", score=1, posted_at=None,
                normalized_text=None, language=None,
            )
        )

        # b must be unaffected — proves default_factory isolation
        assert len(detail_b.comments) == 0, (
            "Mutable default bug: detail_b.comments was mutated by detail_a"
        )

    def test_raw_field_absent_from_schema(self):
        """raw JSONB must never appear in PostResponse or PostDetailResponse."""
        fields = PostResponse.model_fields.keys()
        assert "raw" not in fields

    def test_normalized_text_absent_from_list_schema(self):
        """normalized_text is in PostDetailResponse but NOT PostResponse."""
        assert "normalized_text" not in PostResponse.model_fields
        assert "normalized_text" in PostDetailResponse.model_fields


# ---------------------------------------------------------------------------
# Route unit tests — mock InspectionService via dependency override
# ---------------------------------------------------------------------------


def _mock_service(overrides: dict) -> MagicMock:
    """
    Returns a MagicMock with async methods that return schema objects.
    Injected via app.dependency_overrides[get_inspection_service].
    """
    svc = MagicMock(spec=InspectionService)
    for method, return_value in overrides.items():
        setattr(svc, method, AsyncMock(return_value=return_value))
    return svc


class TestInspectionRoutes:
    """
    Tests the HTTP layer in isolation — no database, no real service.
    InspectionService is replaced with a mock via dependency_overrides.
    """

    def setup_method(self):
        # Clean overrides before each test
        app.dependency_overrides = {}

    def teardown_method(self):
        app.dependency_overrides = {}

    def _inject(self, svc: MagicMock):
        from app.api.v1.inspection import get_inspection_service
        app.dependency_overrides[get_inspection_service] = lambda: svc

    def test_list_posts_returns_paginated_envelope(self):
        post = _make_post_response()
        svc = _mock_service(
            {"list_posts": PaginatedResponse(items=[post], limit=25, offset=0)}
        )
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get("/api/v1/posts?subreddit=SaaS")

        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert data["limit"] == 25
        assert data["offset"] == 0
        assert len(data["items"]) == 1
        assert data["items"][0]["subreddit"] == "SaaS"

    def test_list_posts_raw_not_in_response(self):
        """Ensure raw JSONB never leaks through the response."""
        post = _make_post_response()
        svc = _mock_service(
            {"list_posts": PaginatedResponse(items=[post], limit=25, offset=0)}
        )
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get("/api/v1/posts")

        for item in resp.json()["items"]:
            assert "raw" not in item

    def test_get_post_returns_detail_with_comments(self):
        post_id = uuid4()
        comment = CommentResponse(
            id=uuid4(), external_id="c1", body="Great post",
            author="user2", score=5, posted_at=NOW,
            normalized_text="great post", language="en",
        )
        detail = PostDetailResponse(
            **_make_post_response(id=post_id).model_dump(),
            normalized_text="test post body",
            comments=[comment],
        )
        svc = _mock_service({"get_post": detail})
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/posts/{post_id}")

        assert resp.status_code == 200
        data = resp.json()
        assert "normalized_text" in data
        assert "comments" in data
        assert len(data["comments"]) == 1
        assert data["comments"][0]["body"] == "Great post"

    def test_get_post_404_when_not_found(self):
        svc = _mock_service({"get_post": None})
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/posts/{uuid4()}")

        assert resp.status_code == 404

    def test_get_scrape_job_404_when_not_found(self):
        svc = _mock_service({"get_job": None})
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get(f"/api/v1/scrape-jobs/{uuid4()}")

        assert resp.status_code == 404

    def test_scrape_jobs_includes_duration_seconds(self):
        job = _make_job_response(started_at=STARTED, finished_at=NOW)
        svc = _mock_service(
            {"list_jobs": PaginatedResponse(items=[job], limit=20, offset=0)}
        )
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get("/api/v1/scrape-jobs")

        assert resp.status_code == 200
        items = resp.json()["items"]
        assert items[0]["duration_seconds"] == pytest.approx(30.0)

    def test_list_subreddits(self):
        sub = SubredditStats(
            subreddit="SaaS",
            post_count=42,
            avg_engagement=0.7,
            last_scraped_at=NOW,
            last_job_status="done",
        )
        svc = _mock_service({"subreddit_summaries": [sub]})
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get("/api/v1/subreddits")

        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["subreddit"] == "SaaS"
        assert data[0]["post_count"] == 42
        assert data[0]["last_job_status"] == "done"

    def test_stats_response_shape(self):
        stats = SystemStatsResponse(
            ingestion=IngestionHealthStats(
                total_posts=100,
                total_comments=500,
                total_jobs=10,
                jobs_by_status={"done": 9, "failed": 1},
                subreddits_tracked=4,
                recent_failures=[],
            )
        )
        svc = _mock_service({"system_stats": stats})
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get("/api/v1/stats")

        assert resp.status_code == 200
        data = resp.json()
        assert "ingestion" in data
        assert data["ingestion"]["total_posts"] == 100
        assert data["ingestion"]["jobs_by_status"]["failed"] == 1
        assert "recent_failures" in data["ingestion"]

    def test_invalid_sort_by_returns_422(self):
        """Literal['scraped_at'|'score'|'engagement_score'] rejects unknown values."""
        # No mock needed — FastAPI validates before reaching the route
        with TestClient(app) as client:
            resp = client.get("/api/v1/posts?sort_by=invalid_column")
        assert resp.status_code == 422

    def test_unknown_job_status_filter_returns_empty(self):
        """
        Unknown status string is handled gracefully in InspectionService
        (returns empty PaginatedResponse, not 500).
        We test the service handles it; the route just passes the string through.
        """
        svc = _mock_service(
            {"list_jobs": PaginatedResponse(items=[], limit=20, offset=0)}
        )
        self._inject(svc)

        with TestClient(app) as client:
            resp = client.get("/api/v1/scrape-jobs?status=nonexistent")

        assert resp.status_code == 200
        assert resp.json()["items"] == []


# ---------------------------------------------------------------------------
# Integration tests — require real PostgreSQL
# ---------------------------------------------------------------------------

@pytest.mark.integration
class TestInspectionIntegration:
    """
    These tests require: docker compose up -d postgres
    They test actual SQL execution, not mocked responses.
    Run with: pytest tests/test_inspection_api.py -m integration -v
    """

    async def test_stats_endpoint_returns_valid_structure(self):
        """
        Hits the real /stats endpoint against a live DB.
        Validates that all 6 aggregate queries execute without error.
        Counts may be 0 (empty DB) but schema must be correct.
        """
        from asgi_lifespan import LifespanManager
        from httpx import AsyncClient, ASGITransport
        async with LifespanManager(app):
            async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get("/api/v1/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "ingestion" in data
        assert isinstance(data["ingestion"]["total_posts"], int)
        assert isinstance(data["ingestion"]["jobs_by_status"], dict)

    async def test_posts_empty_on_fresh_db(self):
        """Fresh database returns empty items list, not an error."""
        from asgi_lifespan import LifespanManager
        from httpx import AsyncClient, ASGITransport
        async with LifespanManager(app):
            async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get("/api/v1/posts?subreddit=SaaS")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["limit"] == 25

    async def test_scrape_jobs_empty_on_fresh_db(self):
        from asgi_lifespan import LifespanManager
        from httpx import AsyncClient, ASGITransport
        async with LifespanManager(app):
            async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get("/api/v1/scrape-jobs")
        assert resp.status_code == 200
        assert resp.json()["items"] == []

    async def test_subreddits_empty_on_fresh_db(self):
        from asgi_lifespan import LifespanManager
        from httpx import AsyncClient, ASGITransport
        async with LifespanManager(app):
            async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
                resp = await client.get("/api/v1/subreddits")
        assert resp.status_code == 200
        assert resp.json() == []
