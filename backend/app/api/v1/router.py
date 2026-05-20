"""
API v1 router — registers all sub-routers.

M3C adds the inspection router under no extra prefix.
All inspection endpoints live at /api/v1/{resource}.
"""
from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.inspection import router as inspection_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(inspection_router)
