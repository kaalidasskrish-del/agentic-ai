from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from starlette.requests import Request

from softwaretestpilot_api.api.metrics import application_metrics
from softwaretestpilot_api.middleware.rate_limit import RateLimitMiddleware


async def _metrics_route(request: Request):
    body = await application_metrics(request)
    return JSONResponse(body)


def test_metrics_endpoint_reflects_counters() -> None:
    metrics_app = Starlette()
    metrics_app.state.metrics_counters = {
        "http_requests_total": 10,
        "http_errors_total": 1,
        "rate_limited_total": 2,
    }
    metrics_app.add_route("/api/v1/metrics", _metrics_route, methods=["GET"])
    body = TestClient(metrics_app).get("/api/v1/metrics").json()
    assert body["http_requests_total"] == 10
    assert body["rate_limited_total"] == 2


def test_auth_rate_limit_middleware_returns_429() -> None:
    async def register(_request):
        return JSONResponse({"ok": True})

    starlette_app = Starlette(routes=[Route("/api/v1/auth/register", register, methods=["POST"])])
    starlette_app.state.metrics_counters = {}
    starlette_app.add_middleware(RateLimitMiddleware, requests_per_minute=2)
    http = TestClient(starlette_app)
    assert http.post("/api/v1/auth/register").status_code == 200
    assert http.post("/api/v1/auth/register").status_code == 200
    blocked = http.post("/api/v1/auth/register")
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"
    assert starlette_app.state.metrics_counters["rate_limited_total"] >= 1