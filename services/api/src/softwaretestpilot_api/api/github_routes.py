
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.import_schemas import (
    GitHubConnectionResponse,
    GitHubConnectRequest,
    GitHubRepositoryResponse,
)
from softwaretestpilot_api.application import import_service
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User

router = APIRouter(prefix="/github", tags=["github"])


@router.post("/connection", response_model=GitHubConnectionResponse)
async def connect_github(
    body: GitHubConnectRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> GitHubConnectionResponse:
    row = await import_service.connect_github(
        db, settings, actor=user, access_token=body.access_token
    )
    return GitHubConnectionResponse(github_login=row.github_login)


@router.get("/repositories", response_model=list[GitHubRepositoryResponse])
async def list_repositories(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> list[GitHubRepositoryResponse]:
    repos = await import_service.list_github_repositories(db, settings, actor=user)
    return [GitHubRepositoryResponse(**item) for item in repos]

