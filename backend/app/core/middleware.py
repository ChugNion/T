"""HTTP middleware — request logging with structured context."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("app.request")


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log method, path, status, and duration for every request."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        start = time.perf_counter()

        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000

        log_record = logger.makeRecord(
            logger.name,
            logging.INFO,
            "",
            0,
            f"{request.method} {request.url.path} {response.status_code} {duration_ms:.1f}ms",
            (),
            None,
        )
        log_record.request_id = request_id
        logger.handle(log_record)

        response.headers["X-Request-ID"] = request_id
        return response
