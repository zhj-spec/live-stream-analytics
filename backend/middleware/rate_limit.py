"""IP-based rate limiting middleware using in-memory token bucket."""

import time
from collections import defaultdict
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.exceptions import RateLimitExceededError
from backend.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple IP-based rate limiter using a sliding window counter.

    In production, replace with Redis-based rate limiter for distributed usage.
    """

    def __init__(self, app, **kwargs):
        super().__init__(app, **kwargs)
        self._requests: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        settings = get_settings()

        if not settings.app.rate_limit_enabled:
            return await call_next(request)

        # Skip rate limiting for health/monitoring endpoints
        if request.url.path in ("/api/v1/monitoring/health", "/api/v1/monitoring/metrics"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window = settings.app.rate_limit_window_seconds

        # Clean old entries
        self._requests[client_ip] = [
            t for t in self._requests[client_ip] if now - t < window
        ]

        if len(self._requests[client_ip]) >= settings.app.rate_limit_requests:
            retry_after = int(window - (now - self._requests[client_ip][0]))
            raise RateLimitExceededError(retry_after=max(1, retry_after))

        self._requests[client_ip].append(now)
        return await call_next(request)
