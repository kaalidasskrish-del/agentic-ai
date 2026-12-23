import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.workflow_schemas import (
    AgentExecutionResponse,
    RequirementRecordResponse,
    WorkflowRunResponse,
)
from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.requirement_analysis_service import (
    create_requirement_analysis_run,
    retry_requirement_analysis,
)
from softwaretestpilot_api.application.workspace_service import require_membership
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.domain.permissions import PROJECT_READ, has_role
from softwaretestpilot_api.infrastructure.models.entities import Project, User
from softwaretestpilot_api.infrastructure.models.requirement_entities import RequirementRecord
from softwaretestpilot_api.infrastructure.models.workflow_entities import (
    AgentExecution,
    WorkflowRun,
)
from softwaretestpilot_api.infrastructure.temporal import connect_temporal

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}",
    tags=["workflows"],
)


async def get_temporal_client(settings: ApiSettings = Depends(get_settings)) -> Client:
    return await connect_temporal(settings)


def _agent_execution_response(row: AgentExecution) -> AgentExecutionResponse:
    return AgentExecutionResponse(
        id=row.id,
        workflow_run_id=row.workflow_run_id,
        agent_id=row.agent_id,
        agent_version=row.agent_version,
        status=row.status.value if hasattr(row.status, "value") else str(row.status),
        provider_name=row.provider_name,
        model_name=row.model_name,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        estimated_cost_usd=row.estimated_cost_usd,
        correlation_id=row.correlation_id,
        retry_count=row.retry_count,
        error_code=row.error_code,
        error_message=row.error_message,
        started_at=row.started_at,
        completed_at=row.completed_at,
        created_at=row.created_at,
    )


def _workflow_run_response(
    row: WorkflowRun, executions: list[AgentExecution]
) -> WorkflowRunResponse:
    return WorkflowRunResponse(
        id=row.id,
        workspace_id=row.workspace_id,
        project_id=row.project_id,
        project_version_id=row.project_version_id,
        workflow_type=row.workflow_type.value
        if hasattr(row.workflow_type, "value")
        else str(row.workflow_type),
        status=row.status.value if hasattr(row.status, "value") else str(row.status),
        correlation_id=row.correlation_id,
        temporal_workflow_id=row.temporal_workflow_id,
        failure_code=row.failure_code,
        failure_message=row.failure_message,
        started_at=row.started_at,
        completed_at=row.completed_at,
        created_at=row.created_at,
        agent_executions=[_agent_execution_response(item) for item in executions],
    )


async def assert_can_read_project(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    if not has_role(membership.role, PROJECT_READ):
        raise ApplicationError("forbidden", "You are not allowed to view this project.", 403)
    project = await db.get(Project, project_id)
    if project is None or project.workspace_id != workspace_id:
        raise ApplicationError("not_found", "Project not found.", 404)


@router.get("/workflows", response_model=list[WorkflowRunResponse])
async def list_workflow_runs(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[WorkflowRunResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    runs = list(
        (
            await db.scalars(
                select(WorkflowRun)
                .where(WorkflowRun.workspace_id == workspace_id)
                .where(WorkflowRun.project_id == project_id)
                .order_by(WorkflowRun.created_at.desc())
            )
        ).all()
    )
    results: list[WorkflowRunResponse] = []
    for run in runs:
        executions = list(
            (
                await db.scalars(
                    select(AgentExecution)
                    .where(AgentExecution.workflow_run_id == run.id)
                    .order_by(AgentExecution.created_at.asc())
                )
            ).all()
        )
        results.append(_workflow_run_response(run, executions))
    return results


@router.get("/workflows/{workflow_run_id}", response_model=WorkflowRunResponse)
async def get_workflow_run(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> WorkflowRunResponse:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    run = await db.get(WorkflowRun, workflow_run_id)
    if run is None or run.workspace_id != workspace_id or run.project_id != project_id:
        raise ApplicationError("not_found", "Workflow run not found.", 404)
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
    "/versions/{project_version_id}/requirements/analyze",
    response_model=WorkflowRunResponse,
)
async def start_requirement_analysis(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await create_requirement_analysis_run(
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


@router.post("/workflows/{workflow_run_id}/retry", response_model=WorkflowRunResponse)
async def retry_workflow_run(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> WorkflowRunResponse:
    run = await retry_requirement_analysis(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        workflow_run_id=workflow_run_id,
        actor=user,
    )
    await db.refresh(run)
    return _workflow_run_response(run, [])


@router.get(
    "/versions/{project_version_id}/requirements",
    response_model=list[RequirementRecordResponse],
)
async def list_requirements(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[RequirementRecordResponse]:
    await assert_can_read_project(
        db, workspace_id=workspace_id, project_id=project_id, user_id=user.id
    )
    rows = list(
        (
            await db.scalars(
                select(RequirementRecord)
                .where(RequirementRecord.workspace_id == workspace_id)
                .where(RequirementRecord.project_id == project_id)
                .where(RequirementRecord.project_version_id == project_version_id)
                .order_by(RequirementRecord.stable_id.asc())
            )
        ).all()
    )
    return [
        RequirementRecordResponse(
            id=row.id,
            stable_id=row.stable_id,
            category=row.category,
            description=row.description,
            priority=row.priority,
            source_reference=row.source_reference,
            confidence=row.confidence,
            is_inferred=row.is_inferred,
            acceptance_criteria=list(row.acceptance_criteria or []),
            dependencies=list(row.dependencies or []),
            ambiguities=list(row.ambiguities or []),
            validation_status=row.validation_status.value
            if hasattr(row.validation_status, "value")
            else str(row.validation_status),
            workflow_run_id=row.workflow_run_id,
            agent_execution_id=row.agent_execution_id,
            created_at=row.created_at,
        )
        for row in rows
    ]
