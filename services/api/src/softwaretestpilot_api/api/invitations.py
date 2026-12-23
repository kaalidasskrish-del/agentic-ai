from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.schemas import AcceptInvitationRequest, WorkspaceMemberResponse
from softwaretestpilot_api.application import workspace_service
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User

router = APIRouter(prefix="/invitations", tags=["invitations"])


@router.post("/accept", response_model=WorkspaceMemberResponse)
async def accept_invitation(
    body: AcceptInvitationRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> WorkspaceMemberResponse:
    member = await workspace_service.accept_invitation(
        db, settings, raw_token=body.token, user=user
    )
    await db.refresh(member, attribute_names=["user"])
    return WorkspaceMemberResponse.model_validate(member)
