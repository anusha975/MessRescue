from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-client sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, key: Tuple[str, str], limit: int, window_seconds: int = 60) -> Tuple[bool, int, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, 0, retry_after
            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0


rate_limiter = SlidingWindowRateLimiter()

SENSITIVE_PATH_PREFIXES = (
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/reset-password",
    "/api/v1/menus/extract",
    "/api/v1/orders/checkout",
    "/api/orders/checkout",
    "/api/v1/mcp/order",
    "/api/mcp/order",
)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply per-IP/route-bucket rate limiting with standard X-RateLimit-* headers."""

    async def dispatch(self, request: Request, call_next):
        settings_provider = request.app.dependency_overrides.get(get_settings, get_settings)
        settings = settings_provider()
        path = request.url.path
        if not settings.RATE_LIMIT_ENABLED or path in ("/health", "/health/ready", "/docs", "/redoc", "/openapi.json"):
            return await call_next(request)

        # Allow explicit test-harness bypass only when custom header not present, or honor custom limit
        client_ip = request.client.host if request.client else "unknown"
        is_sensitive = any(path.startswith(prefix) for prefix in SENSITIVE_PATH_PREFIXES)
        bucket_name = "sensitive" if is_sensitive else "standard"
        limit = (
            settings.RATE_LIMIT_SENSITIVE_PER_MINUTE
            if is_sensitive
            else settings.RATE_LIMIT_PER_MINUTE
        )

        allowed, remaining, retry_after = rate_limiter.check((client_ip, bucket_name), limit=limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Rate limit exceeded ({limit} requests/minute for {bucket_name} routes). Retry shortly.",
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
