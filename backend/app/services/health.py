"""Health / readiness checks — no HTTP dependencies."""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings
from app.db.redis import check_redis_connection
from app.db.session import check_db_connection


@dataclass
class DependencyCheck:
    name: str
    status: str  # up | down
    error: str | None = None

    @property
    def is_up(self) -> bool:
        return self.status == "up"


class HealthService:
    @staticmethod
    async def liveness(settings: Settings) -> dict:
        """Lightweight check — process is running (no I/O to dependencies)."""
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": "0.1.0",
            "environment": settings.app_env,
        }

    @staticmethod
    async def readiness() -> dict:
        """Deep check — verifies Postgres and Redis connectivity."""
        db_ok, db_err = await check_db_connection()
        redis_ok, redis_err = await check_redis_connection()

        checks = [
            DependencyCheck("postgres", "up" if db_ok else "down", db_err),
            DependencyCheck("redis", "up" if redis_ok else "down", redis_err),
        ]
        all_up = all(c.is_up for c in checks)

        return {
            "status": "ready" if all_up else "degraded",
            "ready": all_up,
            "checks": {
                c.name: {
                    "status": c.status,
                    **({"error": c.error} if c.error else {}),
                }
                for c in checks
            },
        }
