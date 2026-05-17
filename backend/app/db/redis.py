"""Async Redis connection pool."""

from __future__ import annotations

import logging

from redis.asyncio import ConnectionPool, Redis

logger = logging.getLogger(__name__)

_pool: ConnectionPool | None = None
_client: Redis | None = None


def init_redis(redis_url: str) -> Redis:
    """Create Redis connection pool. Call once at startup."""
    global _pool, _client

    _pool = ConnectionPool.from_url(
        redis_url,
        decode_responses=True,
        max_connections=20,
    )
    _client = Redis(connection_pool=_pool)
    logger.info("Redis client initialized")
    return _client


async def close_redis() -> None:
    """Close Redis connections. Call at shutdown."""
    global _pool, _client

    if _client is not None:
        await _client.aclose()
        _client = None
    if _pool is not None:
        await _pool.disconnect()
        _pool = None
    logger.info("Redis client closed")


def get_redis_client() -> Redis:
    if _client is None:
        raise RuntimeError("Redis not initialized. Call init_redis() during startup.")
    return _client


async def check_redis_connection() -> tuple[bool, str | None]:
    """Ping Redis."""
    if _client is None:
        return False, "Redis not initialized"
    try:
        pong = await _client.ping()
        if pong:
            return True, None
        return False, "Unexpected PING response"
    except Exception as exc:
        logger.warning("Redis health check failed: %s", exc)
        return False, str(exc)
