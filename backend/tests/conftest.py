import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """HTTP client with full app lifespan (connects to real DB/Redis if running)."""
    with TestClient(app) as test_client:
        yield test_client
