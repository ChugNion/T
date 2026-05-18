"""Shared helpers for database integration tests."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.db.session import check_db_connection, dispose_db, init_db


async def setup_test_db() -> None:
    await dispose_db()
    settings = get_settings()
    init_db(settings.database_url)
    ok, err = await check_db_connection()
    if not ok:
        pytest.skip(f"PostgreSQL not available: {err}")


async def teardown_test_db() -> None:
    await dispose_db()
