import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from softwaretestpilot_api.api.ai_routes import router as ai_router
from softwaretestpilot_api.api.auth import router as auth_router
from softwaretestpilot_api.api.automation_routes import router as automation_router
from softwaretestpilot_api.api.execution_routes import router as execution_router
from softwaretestpilot_api.api.github_routes import router as github_router
from softwaretestpilot_api.api.health import router as health_router
from softwaretestpilot_api.api.imports import router as imports_router
from softwaretestpilot_api.api.intelligence_routes import router as intelligence_router
from softwaretestpilot_api.api.invitations import router as invitations_router
from softwaretestpilot_api.api.meta import router as meta_router
from softwaretestpilot_api.api.metrics import router as metrics_router
from softwaretestpilot_api.api.projects import router as projects_router
from softwaretestpilot_api.api.test_engineering_routes import router as test_engineering_router
from softwaretestpilot_api.api.workflows_routes import router as workflows_router
from softwaretestpilot_api.api.workspaces import router as workspaces_router
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.config import get_settings
from softwaretestpilot_api.infrastructure.database import (
    create_database_engine,
    create_session_factory,
)
from softwaretestpilot_api.logging import configure_logging
from softwaretestpilot_api.middleware.rate_limit import RateLimitMiddleware

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_database_engine(settings)
    app.state.database_engine = engine
    app.state.session_factory = create_session_factory(engine)
    app.state.metrics_counters = {
        "http_requests_total": 0,
        "http_errors_total": 0,
        "rate_limited_total": 0,
    }
    logger.info("api_started", extra={"environment": settings.environment})
    try:
        yield
    finally:
        await app.state.database_engine.dispose()
        logger.info("api_stopped")


app = FastAPI(
    title="SoftwareTestPilot API",
    version="0.1.0",
    docs_url="/api/docs" if settings.environment != "production" else None,
    openapi_url="/api/openapi.json" if settings.environment != "production" else None,
    lifespan=lifespan,
)
app.add_middleware(RateLimitMiddleware, requests_per_minute=settings.auth_rate_limit_per_minute)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin).rstrip("/") for origin in settings.cors_origins],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)
app.include_router(health_router, prefix="/api/v1")
app.include_router(meta_router, prefix="/api/v1")
app.include_router(metrics_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(workspaces_router, prefix="/api/v1")
app.include_router(invitations_router, prefix="/api/v1")
app.include_router(projects_router, prefix="/api/v1")
app.include_router(imports_router, prefix="/api/v1")
app.include_router(github_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")
app.include_router(workflows_router, prefix="/api/v1")
app.include_router(test_engineering_router, prefix="/api/v1")
app.include_router(automation_router, prefix="/api/v1")
app.include_router(execution_router, prefix="/api/v1")
app.include_router(intelligence_router, prefix="/api/v1")


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details}}


@app.exception_handler(ApplicationError)
async def application_error_handler(_: Request, exc: ApplicationError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_body(exc.code, exc.message),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content=error_body("validation_error", "Request validation failed.", exc.errors()),
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception(
        "unhandled_request_error",
        extra={"method": request.method, "path": request.url.path},
    )
    return JSONResponse(
        status_code=500,
        content=error_body("internal_error", "An unexpected error occurred."),
    )
