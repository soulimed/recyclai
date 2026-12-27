"""Request correlation and structured access logging — Phase 7B."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("recyclai.access")

SENSITIVE_KEYS = {"password", "access_token", "refresh_token", "authorization", "api_key", "jwt_secret"}


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.state.correlation_id = correlation_id
        started = time.perf_counter()
        response: Response | None = None
        try:
            response = await call_next(request)
            return response
        finally:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            status = response.status_code if response is not None else 500
            logger.info(
                "request method=%s path=%s status=%s duration_ms=%s correlation_id=%s",
                request.method,
                request.url.path,
                status,
                elapsed_ms,
                correlation_id,
            )
            if response is not None:
                response.headers["X-Correlation-ID"] = correlation_id


def redact_mapping(data: dict) -> dict:
    redacted = {}
    for key, value in data.items():
        if str(key).lower() in SENSITIVE_KEYS:
            redacted[key] = "***"
        else:
            redacted[key] = value
    return redacted
