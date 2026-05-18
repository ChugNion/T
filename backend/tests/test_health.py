"""Health endpoint tests."""

import pytest


def test_root_liveness(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "trend-hunter-api"
    assert "environment" in data


def test_v1_liveness(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_v1_readiness_structure(client):
    response = client.get("/api/v1/status")
    data = response.json()
    assert "status" in data
    assert "ready" in data
    assert "checks" in data
    assert "postgres" in data["checks"]
    assert "redis" in data["checks"]
    for name in ("postgres", "redis"):
        assert data["checks"][name]["status"] in ("up", "down")


@pytest.mark.integration
def test_v1_readiness_all_up():
    """Requires: docker compose up -d (postgres + redis)."""
    import asyncio

    from app.core.config import get_settings
    from app.db.redis import close_redis, init_redis
    from app.db.session import dispose_db, init_db
    from app.services.health import HealthService

    async def _run() -> None:
        settings = get_settings()
        init_db(settings.database_url)
        init_redis(settings.redis_url)
        try:
            payload = await HealthService.readiness()
            if not payload["ready"]:
                pytest.skip("Postgres or Redis not available — start docker compose")
            assert payload["status"] == "ready"
            assert payload["checks"]["postgres"]["status"] == "up"
            assert payload["checks"]["redis"]["status"] == "up"
        finally:
            await close_redis()
            await dispose_db()

    asyncio.run(_run())
