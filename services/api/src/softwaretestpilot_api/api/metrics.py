from typing import Any

from fastapi import APIRouter, Request

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("")
async def application_metrics(request: Request) -> dict[str, Any]:
    counters = getattr(request.app.state, "metrics_counters", {})
    return {
        "http_requests_total": int(counters.get("http_requests_total", 0)),
        "http_errors_total": int(counters.get("http_errors_total", 0)),
        "rate_limited_total": int(counters.get("rate_limited_total", 0)),
    }