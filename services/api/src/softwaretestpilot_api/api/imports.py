import uuid

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.import_schemas import (
    DiscoveryFindingResponse,
    GitHubImportRequest,
    ProjectImportResponse,
    ProjectVersionDetailResponse,
    ProjectVersionResponse,
)
from softwaretestpilot_api.application import import_service
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.artifacts import S3ArtifactStore
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.import_entities import (
    DiscoveryFinding,
    DiscoveryJob,
    ProjectImport,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.temporal import connect_temporal

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}/imports",
    tags=["imports"],
)


async def get_temporal_client(settings: ApiSettings = Depends(get_settings)) -> Client:
    return await connect_temporal(settings)


def get_artifact_store(settings: ApiSettings = Depends(get_settings)) -> S3ArtifactStore:
    return S3ArtifactStore(settings)


@router.get("", response_model=list[ProjectImportResponse])
async def list_imports(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[ProjectImportResponse]:
    await import_service.assert_can_import(db, workspace_id=workspace_id, user_id=user.id)
    rows = list(
        (
            await db.scalars(
                select(ProjectImport)
                .where(ProjectImport.workspace_id == workspace_id)
                .where(ProjectImport.project_id == project_id)
                .order_by(ProjectImport.created_at.desc())
            )
        ).all()
    )
    return [ProjectImportResponse.model_validate(row) for row in rows]


@router.get("/versions", response_model=list[ProjectVersionResponse])
async def list_versions(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[ProjectVersionResponse]:
    await import_service.assert_can_import(db, workspace_id=workspace_id, user_id=user.id)
    versions = list(
        (
            await db.scalars(
                select(ProjectVersion)
                .where(ProjectVersion.workspace_id == workspace_id)
                .where(ProjectVersion.project_id == project_id)
                .order_by(ProjectVersion.version_number.desc())
            )
        ).all()
    )
    return [ProjectVersionResponse.model_validate(item) for item in versions]


@router.get("/versions/{version_id}", response_model=ProjectVersionDetailResponse)
async def get_version_detail(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    version_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ProjectVersionDetailResponse:
    await import_service.assert_can_import(db, workspace_id=workspace_id, user_id=user.id)
    version = await db.scalar(
        select(ProjectVersion)
        .where(ProjectVersion.id == version_id)
        .where(ProjectVersion.workspace_id == workspace_id)
        .where(ProjectVersion.project_id == project_id)
    )
    if version is None:
        raise ApplicationError("version_not_found", "Project version not found.", 404)
    job = await db.scalar(select(DiscoveryJob).where(DiscoveryJob.project_version_id == version.id))
    findings: list[DiscoveryFinding] = []
    if job:
        findings = list(
            (
                await db.scalars(
                    select(DiscoveryFinding).where(DiscoveryFinding.discovery_job_id == job.id)
                )
            ).all()
        )
    return ProjectVersionDetailResponse(
        id=version.id,
        version_number=version.version_number,
        label=version.label,
        import_id=version.import_id,
        created_at=version.created_at,
        findings=[DiscoveryFindingResponse.model_validate(item) for item in findings],
    )


@router.post("/github", response_model=ProjectImportResponse, status_code=201)
async def github_import(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    body: GitHubImportRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> ProjectImportResponse:
    row = await import_service.create_github_import(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        actor=user,
        repository=body.repository,
        branch=body.branch,
    )
    return ProjectImportResponse.model_validate(row)


@router.post("/zip", response_model=ProjectImportResponse, status_code=201)
async def upload_zip_import(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
    store: S3ArtifactStore = Depends(get_artifact_store),
) -> ProjectImportResponse:
    payload = await file.read()
    row = await import_service.create_zip_import(
        db,
        settings,
        temporal,
        store,
        workspace_id=workspace_id,
        project_id=project_id,
        actor=user,
        filename=file.filename or "upload.zip",
        payload=payload,
    )
    return ProjectImportResponse.model_validate(row)


@router.get("/{import_id}", response_model=ProjectImportResponse)
async def get_import(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    import_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> ProjectImportResponse:
    row = await import_service.get_import_for_project(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        import_id=import_id,
        user_id=user.id,
    )
    return ProjectImportResponse.model_validate(row)


@router.post("/{import_id}/retry", response_model=ProjectImportResponse, status_code=201)
async def retry_import_route(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    import_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> ProjectImportResponse:
    row = await import_service.retry_import(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        import_id=import_id,
        user_id=user.id,
    )
    return ProjectImportResponse.model_validate(row)


@router.post("/{import_id}/cancel", response_model=ProjectImportResponse)
async def cancel_import(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    import_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    temporal: Client = Depends(get_temporal_client),
) -> ProjectImportResponse:
    row = await import_service.cancel_import(
        db,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        import_id=import_id,
        user_id=user.id,
    )
    return ProjectImportResponse.model_validate(row)
