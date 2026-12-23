from fastapi import APIRouter, Depends

from softwaretestpilot_api.api.deps import get_current_user
from softwaretestpilot_api.api.workflow_schemas import AIProviderStatusResponse
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_shared.ai import provider_status

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status", response_model=AIProviderStatusResponse)
async def ai_status(
    _: User = Depends(get_current_user),
    settings: ApiSettings = Depends(get_settings),
) -> AIProviderStatusResponse:
    raw = provider_status(settings.ai_provider_config())
    return AIProviderStatusResponse(
        provider=str(raw["provider"]),
        configured=bool(raw["configured"]),
        model=str(raw["model"]),
    )
