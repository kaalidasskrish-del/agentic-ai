import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.api.automation_schemas import (
    AutomationArtifactResponse,
    AutomationProjectResponse,
    AutomationValidationResponse,
)
from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.workflow_schemas import WorkflowRunResponse
from softwaretestpilot_api.api.workflows_routes import (
    _workflow_run_response,
    assert_can_read_project,
    get_temporal_client,
)
from softwaretestpilot_api.application.automation_generation_service import (
    create_automation_generation_run,
    signal_automation_approval,
)
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.models.automation_entities import (
    AutomationArtifact,
    AutomationProject,
    AutomationValidationResult,
    TestCaseScriptMapping,
)
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.workflow_entities import AgentExecution

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}",
    tags=["automation"],
)


@router.post(
    "/versions/{project_version_id}/automation/generate",
    response_model=WorkflowRunResponse,
)
async def start_automation_generation(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await create_automation_generation_run(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=project_version_id,
        actor=user,
    )
    await db.refresh(run)
    return _workflow_run_response(run, [])


@router.post(
    "/workflows/{workflow_run_id}/approve-automation",
    response_model=WorkflowRunResponse,
)
async def approve_automation(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await signal_automation_approval(
        db,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        workflow_run_id=workflow_run_id,
        actor=user,
        approve=True,
    )
    executions = list(
        (
            await db.scalars(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .order_by(AgentExecution.created_at.asc())
            )
        ).all()
    )
    return _workflow_run_response(run, executions)


@router.post(
    "/workflows/{workflow_run_id}/reject-automation",
    response_model=WorkflowRunResponse,
)
async def reject_automation(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await signal_automation_approval(
        db,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        workflow_run_id=workflow_run_id,
        actor=user,
        approve=False,
    )
    executions = list(
        (
            await db.scalars(
                select(AgentExecution)
                .where(AgentExecution.workflow_run_id == run.id)
                .order_by(AgentExecution.created_at.asc())
            )
        ).all()
    )
    return _workflow_run_response(run, executions)


@router.get(
    "/versions/{project_version_id}/automation/projects",
    response_model=list[AutomationProjectResponse],
)
async def list_automation_projects(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[AutomationProjectResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    rows = list(
        (
            await db.scalars(
                select(AutomationProject)
                .where(AutomationProject.workspace_id == workspace_id)
                .where(AutomationProject.project_id == project_id)
                .where(AutomationProject.project_version_id == project_version_id)
                .order_by(AutomationProject.created_at.desc())
            )
        ).all()
    )
    return [
        AutomationProjectResponse(
            id=row.id,
            workflow_run_id=row.workflow_run_id,
            strategy_summary=row.strategy_summary,
            target_frameworks=list(row.target_frameworks or []),
            uncertainties=list(row.uncertainties or []),
            status=row.status.value if hasattr(row.status, "value") else str(row.status),
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get(
    "/versions/{project_version_id}/automation/artifacts",
    response_model=list[AutomationArtifactResponse],
)
async def list_automation_artifacts(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    workflow_run_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[AutomationArtifactResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    query = (
        select(AutomationArtifact)
        .where(AutomationArtifact.workspace_id == workspace_id)
        .where(AutomationArtifact.project_id == project_id)
        .join(AutomationProject)
        .where(AutomationProject.project_version_id == project_version_id)
        .order_by(AutomationArtifact.path.asc(), AutomationArtifact.version.asc())
    )
    if workflow_run_id is not None:
        query = query.where(AutomationArtifact.workflow_run_id == workflow_run_id)
    artifacts = list((await db.scalars(query)).all())
    responses: list[AutomationArtifactResponse] = []
    for artifact in artifacts:
        validations = list(
            (
                await db.scalars(
                    select(AutomationValidationResult).where(
                        AutomationValidationResult.automation_artifact_id == artifact.id
                    )
                )
            ).all()
        )
        mappings = list(
            (
                await db.scalars(
                    select(TestCaseScriptMapping).where(
                        TestCaseScriptMapping.automation_artifact_id == artifact.id
                    )
                )
            ).all()
        )
        responses.append(
            AutomationArtifactResponse(
                id=artifact.id,
                path=artifact.path,
                artifact_type=artifact.artifact_type.value
                if hasattr(artifact.artifact_type, "value")
                else str(artifact.artifact_type),
                language=artifact.language,
                content=artifact.content,
                version=artifact.version,
                approval_status=artifact.approval_status.value
                if hasattr(artifact.approval_status, "value")
                else str(artifact.approval_status),
                depends_on_paths=list(artifact.depends_on_paths or []),
                notes=artifact.notes,
                test_case_stable_ids=[item.test_case_stable_id for item in mappings],
                validations=[
                    AutomationValidationResponse(
                        id=item.id,
                        passed=item.passed,
                        errors=list(item.errors or []),
                        warnings=list(item.warnings or []),
                        created_at=item.created_at,
                    )
                    for item in validations
                ],
                created_at=artifact.created_at,
            )
        )
    return responses