from __future__ import annotations

import json
import logging
import time
import uuid
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings

logger = logging.getLogger("mess_rescue.api")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class SecurityAndObservabilityMiddleware(BaseHTTPMiddleware):
    """Attach HTTP security headers, X-Request-ID tracing, and PII-safe structured request logs."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()

        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"

        # Log non-PII telemetry only (never log query secrets, Authorization tokens, emails, or bodies)
        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            )
        )
        return response


def register_exception_handlers(app: FastAPI) -> None:
    """Centralized safe exception handler preventing raw stack trace leakage in production."""

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        settings_provider = request.app.dependency_overrides.get(get_settings, get_settings)
        settings = settings_provider()
        request_id = getattr(request.state, "request_id", uuid.uuid4().hex)
        logger.error(
            json.dumps(
                {
                    "event": "unhandled_exception",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "error_type": type(exc).__name__,
                    "message": str(exc) if settings.DEBUG else "Redacted in non-debug mode",
                }
            )
        )
        return JSONResponse(
            status_code=500,
            content={
                "detail": str(exc) if settings.DEBUG else "Internal server error.",
                "request_id": request_id,
            },
            headers={"X-Request-ID": request_id},
        )
