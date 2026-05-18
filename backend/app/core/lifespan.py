"""Application startup and shutdown lifecycle."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.redis import check_redis_connection, close_redis, init_redis
from app.db.session import check_db_connection, dispose_db, init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    setup_logging(debug=settings.debug, log_level=settings.log_level)
    logger.info("Starting %s [%s]", settings.app_name, settings.app_env)

    if os.getenv("TREND_HUNTER_TESTING") == "1":
        logger.info("Test mode: skipping Postgres/Redis initialization")
        app.state.settings = settings
        yield
        return

    init_db(
        settings.database_url,
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
    )
    init_redis(settings.redis_url)

    db_ok, db_err = await check_db_connection()
    redis_ok, redis_err = await check_redis_connection()

    if not db_ok:
        logger.warning("PostgreSQL unavailable at startup: %s", db_err)
    if not redis_ok:
        logger.warning("Redis unavailable at startup: %s", redis_err)
    if db_ok and redis_ok:
        logger.info("All infrastructure dependencies reachable")

    app.state.settings = settings

    yield

    logger.info("Shutting down %s", settings.app_name)
    await close_redis()
    await dispose_db()
