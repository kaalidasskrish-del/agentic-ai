import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.api.deps import (
    get_current_user,
    get_db_session,
    get_workspace_membership,
)
from softwaretestpilot_api.api.schemas import (
    InvitationCreatedResponse,
    InviteMemberRequest,
    UpdateMemberRoleRequest,
    WorkspaceCreateRequest,
    WorkspaceMemberResponse,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from softwaretestpilot_api.application import workspace_service
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.entities import User, WorkspaceMember

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=list[WorkspaceResponse])
async def list_workspaces(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[WorkspaceResponse]:
    workspaces = await workspace_service.list_workspaces_for_user(db, user_id=user.id)
    return [WorkspaceResponse.model_validate(item) for item in workspaces]


@router.post("", response_model=WorkspaceResponse, status_code=201)
async def create_workspace(
    body: WorkspaceCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    workspace = await workspace_service.create_workspace(
        db,
        owner=user,
        name=body.name,
        description=body.description,
    )
    return WorkspaceResponse.model_validate(workspace)


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    workspace = await workspace_service.get_workspace_for_user(
        db, workspace_id=workspace_id, user_id=user.id
    )
    return WorkspaceResponse.model_validate(workspace)


@router.patch("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: uuid.UUID,
    body: WorkspaceUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    workspace = await workspace_service.update_workspace(
        db,
        workspace_id=workspace_id,
        actor=user,
        name=body.name,
        description=body.description,
    )
    return WorkspaceResponse.model_validate(workspace)


@router.delete("/{workspace_id}", status_code=204)
async def delete_workspace(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await workspace_service.delete_workspace(db, workspace_id=workspace_id, actor=user)


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberResponse])
async def list_members(
    workspace_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[WorkspaceMemberResponse]:
    members = await workspace_service.list_members(db, workspace_id=workspace_id, actor_id=user.id)
    return [WorkspaceMemberResponse.model_validate(item) for item in members]


@router.post(
    "/{workspace_id}/invitations",
    response_model=InvitationCreatedResponse,
    status_code=201,
)
async def invite_member(
    workspace_id: uuid.UUID,
    body: InviteMemberRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> InvitationCreatedResponse:
    invitation, raw_token = await workspace_service.invite_member(
        db,
        settings,
        workspace_id=workspace_id,
        actor=user,
        email=body.email,
        role=body.role,
    )
    payload = InvitationCreatedResponse.model_validate(invitation)
    if settings.environment != "production":
        payload.accept_token = raw_token
    return payload


@router.patch("/{workspace_id}/members/{member_user_id}", response_model=WorkspaceMemberResponse)
async def update_member_role(
    workspace_id: uuid.UUID,
    member_user_id: uuid.UUID,
    body: UpdateMemberRoleRequest,
    _: WorkspaceMember = Depends(get_workspace_membership),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceMemberResponse:
    member = await workspace_service.update_member_role(
        db,
        workspace_id=workspace_id,
        actor=user,
        target_user_id=member_user_id,
        role=body.role,
    )
    await db.refresh(member, attribute_names=["user"])
    return WorkspaceMemberResponse.model_validate(member)


@router.delete("/{workspace_id}/members/{member_user_id}", status_code=204)
async def remove_member(
    workspace_id: uuid.UUID,
    member_user_id: uuid.UUID,
    _: WorkspaceMember = Depends(get_workspace_membership),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> None:
    await workspace_service.remove_member(
        db,
        workspace_id=workspace_id,
        actor=user,
        target_user_id=member_user_id,
    )
