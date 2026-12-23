from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_shared.ai import provider_status

router = APIRouter(prefix="/meta", tags=["meta"])

PLATFORM_PHASE = "7-intelligence-verified"


class PlatformMetaResponse(BaseModel):
    product: Literal["SoftwareTestPilot"] = "SoftwareTestPilot"
    api_version: str
    environment: str
    platform_phase: str
    intelligence_routes: bool = True
    execution_routes: bool = True
    ai_provider: str
    ai_configured: bool


@router.get("", response_model=PlatformMetaResponse)
async def platform_meta(settings: ApiSettings = Depends(get_settings)) -> PlatformMetaResponse:
    ai = provider_status(settings.ai_provider_config())
    return PlatformMetaResponse(
        api_version="0.1.0",
        environment=settings.environment,
        platform_phase=PLATFORM_PHASE,
        ai_provider=str(ai["provider"]),
        ai_configured=bool(ai["configured"]),
    )