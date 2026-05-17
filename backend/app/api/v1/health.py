"""Health and readiness HTTP endpoints."""

from fastapi import APIRouter, Response, status

from app.api.deps import SettingsDep
from app.services.health import HealthService

router = APIRouter(tags=["health"])


@router.get("/health")
async def liveness(settings: SettingsDep) -> dict:
    """
    Liveness probe — returns 200 if the API process is alive.
    Does not check external dependencies (safe for orchestrator restarts).
    """
    return await HealthService.liveness(settings)


@router.get("/status")
async def readiness(response: Response) -> dict:
    """
    Readiness probe — verifies Postgres and Redis.
    Returns HTTP 503 when any dependency is unreachable.
    """
    payload = await HealthService.readiness()
    if not payload["ready"]:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload
