"""Request/response logging middleware with correlation IDs."""

import time
import uuid
import contextvars
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

logger = structlog.get_logger("backend.http")

correlation_id_ctx = contextvars.ContextVar("correlation_id", default="")


class LoggingMiddleware(BaseHTTPMiddleware):
    """Logs every HTTP request with timing and correlation ID.

    Adds:
    - X-Request-ID header (generated if not present)
    - X-Correlation-ID header (propagated or generated)
    - Structured log entry with method, path, status, duration
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Get or generate correlation ID
        correlation_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4())[:8])
        correlation_id_ctx.set(correlation_id)

        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        start_time = time.time()

        # Log request
        logger.info(
            "request_started",
            method=request.method,
            path=request.url.path,
            query=str(request.query_params) if request.query_params else "",
            client_ip=request.client.host if request.client else "unknown",
            correlation_id=correlation_id,
            request_id=request_id,
        )

        try:
            response = await call_next(request)
        except Exception as exc:
            duration_ms = (time.time() - start_time) * 1000
            logger.error(
                "request_failed",
                method=request.method,
                path=request.url.path,
                error=str(exc),
                duration_ms=round(duration_ms, 2),
                correlation_id=correlation_id,
                request_id=request_id,
            )
            raise

        duration_ms = (time.time() - start_time) * 1000

        # Add headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Correlation-ID"] = correlation_id

        # Log response
        log_method = logger.info if response.status_code < 400 else logger.warning
        if response.status_code >= 500:
            log_method = logger.error

        log_method(
            "request_completed",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
            correlation_id=correlation_id,
            request_id=request_id,
        )

        return response
