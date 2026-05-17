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
def test_v1_readiness_all_up(client):
    """Requires: docker compose up -d (postgres + redis)."""
    response = client.get("/api/v1/status")
    data = response.json()
    if not data["ready"]:
        pytest.skip("Postgres or Redis not available — start docker compose")
    assert response.status_code == 200
    assert data["status"] == "ready"
    assert data["checks"]["postgres"]["status"] == "up"
    assert data["checks"]["redis"]["status"] == "up"
