import pytest
from fastapi.testclient import TestClient

from app.main import app

@pytest.fixture
def client(monkeypatch) -> TestClient:
    """
    HTTP client for unit tests — does not bind asyncpg to TestClient's event loop.
    Integration tests use db_session fixture instead.
    """
    monkeypatch.setenv("TREND_HUNTER_TESTING", "1")
    with TestClient(app) as test_client:
        yield test_client
    monkeypatch.delenv("TREND_HUNTER_TESTING", raising=False)
