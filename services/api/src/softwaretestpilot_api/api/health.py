import socket
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from softwaretestpilot_api.config import ApiSettings, get_settings

router = APIRouter(prefix="/health", tags=["health"])

DependencyStatus = Literal["ok", "unavailable", "skipped"]


class HealthResponse(BaseModel):
    status: Literal["ok"]


class SummaryHealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: DependencyStatus
    temporal: DependencyStatus


@router.get("", response_model=SummaryHealthResponse)
async def health_summary(
    request: Request,
    settings: ApiSettings = Depends(get_settings),
) -> SummaryHealthResponse:
    db_status: DependencyStatus = "ok"
    try:
        async with request.app.state.database_engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        db_status = "unavailable"

    temporal_status: DependencyStatus = "skipped"
    if settings.temporal_address:
        host, _, port_text = settings.temporal_address.partition(":")
        port = int(port_text or "7233")
        try:
            with socket.create_connection((host or "localhost", port), timeout=2.0):
                temporal_status = "ok"
        except OSError:
            temporal_status = "unavailable"

    overall: Literal["ok", "degraded"] = "ok"
    if db_status != "ok":
        overall = "degraded"
    if db_status == "unavailable":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "health_degraded",
                "database": db_status,
                "temporal": temporal_status,
            },
        )
    return SummaryHealthResponse(
        status=overall,
        database=db_status,
        temporal=temporal_status,
    )


@router.get("/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=HealthResponse)
async def readiness(request: Request) -> HealthResponse:
    try:
        async with request.app.state.database_engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "database_unavailable", "message": "Database is unavailable."},
        ) from exc
    return HealthResponse(status="ok")
