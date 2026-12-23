from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_RATE_WINDOW_SECONDS = 60


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: Any, *, requests_per_minute: int = 120) -> None:
        super().__init__(app)
        self._limit = max(1, requests_per_minute)
        self._buckets: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        counters = getattr(request.app.state, "metrics_counters", None)
        if counters is not None:
            counters["http_requests_total"] = counters.get("http_requests_total", 0) + 1

        if request.url.path.startswith("/api/v1/auth/"):
            client = request.client.host if request.client else "unknown"
            now = time.time()
            bucket = self._buckets[client]
            self._buckets[client] = [t for t in bucket if now - t < _RATE_WINDOW_SECONDS]
            if len(self._buckets[client]) >= self._limit:
                if counters is not None:
                    counters["rate_limited_total"] = counters.get("rate_limited_total", 0) + 1
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limited",
                            "message": "Too many authentication requests.",
                        }
                    },
                )
            self._buckets[client].append(now)

        response = await call_next(request)
        if response.status_code >= 500 and counters is not None:
            counters["http_errors_total"] = counters.get("http_errors_total", 0) + 1
        return response