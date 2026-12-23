import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.schemas import (
    PaginatedProjectsResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
)
from softwaretestpilot_api.application import project_service
from softwaretestpilot_api.infrastructure.models.entities import User

router = APIRouter(prefix="/workspaces/{workspace_id}/projects", tags=["projects"])


@router.get("", response_model=PaginatedProjectsResponse)
async def list_projects(
    workspace_id: uuid.UUID,
    include_archived: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedProjectsResponse:
    projects = await project_service.list_projects(
        db,
        workspace_id=workspace_id,
        user_id=user.id,
        include_archived=include_archived,
    )
    items = [ProjectResponse.model_validate(item) for item in projects]
    return PaginatedProjectsResponse(items=items, total=len(items))


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    workspace_id: uuid.UUID,
    body: ProjectCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await project_service.create_project(
        db,
        workspace_id=workspace_id,
        actor=user,
        name=body.name,
        description=body.description,
        primary_language=body.primary_language,
        technology_tags=body.technology_tags,
    )
    return ProjectResponse.model_validate(project)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await project_service.get_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    body: ProjectUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await project_service.update_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        actor=user,
        name=body.name,
        description=body.description,
        primary_language=body.primary_language,
        technology_tags=body.technology_tags,
    )
    return ProjectResponse.model_validate(project)


@router.post("/{project_id}/archive", response_model=ProjectResponse)
async def archive_project(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await project_service.archive_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        actor=user,
    )
    return ProjectResponse.model_validate(project)
