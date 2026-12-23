import uuid

from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.execution_schemas import (
    ExecutionArtifactResponse,
    ExecutionDetailResponse,
    ExecutionEventResponse,
    ExecutionRunResponse,
    ExecutionTaskResponse,
    StartExecutionRequest,
    TestResultResponse,
)
from softwaretestpilot_api.api.workflows_routes import assert_can_read_project, get_temporal_client
from softwaretestpilot_api.application.execution_service import (
    cancel_execution_run,
    create_execution_run,
    get_execution_run,
    list_execution_artifacts,
    list_execution_events,
    list_execution_runs,
    list_execution_tasks,
    list_test_results,
)
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.infrastructure.artifacts import S3ArtifactStore
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.execution_entities import ExecutionRun

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}",
    tags=["executions"],
)


def _run_response(row: ExecutionRun) -> ExecutionRunResponse:
    return ExecutionRunResponse(
        id=row.id,
        workflow_run_id=row.workflow_run_id,
        automation_project_id=row.automation_project_id,
        project_version_id=row.project_version_id,
        parent_execution_run_id=row.parent_execution_run_id,
        correlation_id=row.correlation_id,
        target_base_url=row.target_base_url,
        environment_name=row.environment_name,
        status=row.status.value,
        error_class=row.error_class.value if row.error_class else None,
        failure_message=row.failure_message,
        started_at=row.started_at,
        completed_at=row.completed_at,
        duration_ms=row.duration_ms,
        runner_mode=row.runner_mode,
        created_at=row.created_at,
    )


async def _detail(
    db: AsyncSession,
    settings: ApiSettings,
    execution: ExecutionRun,
) -> ExecutionDetailResponse:
    store = S3ArtifactStore(settings)
    tasks = await list_execution_tasks(db, execution.id)
    results = await list_test_results(db, execution.id)
    events = await list_execution_events(db, execution.id)
    artifacts = await list_execution_artifacts(db, execution.id)
    artifact_rows: list[ExecutionArtifactResponse] = []
    for artifact in artifacts:
        try:
            url = await store.signed_download_url(artifact.silo_key)
        except Exception:
            url = None
        artifact_rows.append(
            ExecutionArtifactResponse(
                id=artifact.id,
                evidence_type=artifact.evidence_type.value,
                silo_key=artifact.silo_key,
                content_type=artifact.content_type,
                byte_size=artifact.byte_size,
                download_url=url,
                test_result_id=artifact.test_result_id,
            )
        )
    return ExecutionDetailResponse(
        run=_run_response(execution),
        tasks=[
            ExecutionTaskResponse(
                id=task.id,
                task_kind=task.task_kind.value,
                sequence=task.sequence,
                artifact_path=task.artifact_path,
                artifact_version=task.artifact_version,
                automation_artifact_id=task.automation_artifact_id,
                status=task.status.value,
                duration_ms=task.duration_ms,
                failure_message=task.failure_message,
            )
            for task in tasks
        ],
        results=[
            TestResultResponse(
                id=result.id,
                execution_task_id=result.execution_task_id,
                test_case_stable_id=result.test_case_stable_id,
                test_name=result.test_name,
                status=result.status.value,
                duration_ms=result.duration_ms,
                failure_message=result.failure_message,
                output_excerpt=result.output_excerpt,
            )
            for result in results
        ],
        events=[
            ExecutionEventResponse(
                id=event.id,
                event_type=event.event_type.value,
                message=event.message,
                payload=event.payload,
                created_at=event.created_at,
            )
            for event in events
        ],
        artifacts=artifact_rows,
    )


@router.get("/executions", response_model=list[ExecutionRunResponse])
async def list_executions(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[ExecutionRunResponse]:
    await assert_can_read_project(db, workspace_id=workspace_id, project_id=project_id, user_id=user.id)
    rows = await list_execution_runs(db, workspace_id=workspace_id, project_id=project_id)
    return [_run_response(row) for row in rows]


@router.post("/executions", response_model=ExecutionDetailResponse)
async def start_execution(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    body: StartExecutionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ExecutionDetailResponse:
    execution = await create_execution_run(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        automation_project_id=body.automation_project_id,
        target_base_url=body.target_base_url,
        actor=user,
        idempotency_key=idempotency_key or body.idempotency_key,
        environment_name=body.environment_name,
    )
    await db.commit()
    await db.refresh(execution)
    return await _detail(db, settings, execution)


@router.get("/executions/{execution_run_id}", response_model=ExecutionDetailResponse)
async def get_execution(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    execution_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> ExecutionDetailResponse:
    await assert_can_read_project(db, workspace_id=workspace_id, project_id=project_id, user_id=user.id)
    execution = await get_execution_run(
        db, workspace_id=workspace_id, project_id=project_id, execution_run_id=execution_run_id
    )
    return await _detail(db, settings, execution)


@router.post("/executions/{execution_run_id}/cancel", response_model=ExecutionRunResponse)
async def cancel_execution(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    execution_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    temporal: Client = Depends(get_temporal_client),
) -> ExecutionRunResponse:
    execution = await cancel_execution_run(
        db,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        execution_run_id=execution_run_id,
        actor=user,
    )
    await db.commit()
    return _run_response(execution)


@router.post(
    "/executions/{execution_run_id}/rerun",
    response_model=ExecutionDetailResponse,
)
async def rerun_execution(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    execution_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> ExecutionDetailResponse:
    prior = await get_execution_run(
        db, workspace_id=workspace_id, project_id=project_id, execution_run_id=execution_run_id
    )
    execution = await create_execution_run(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        automation_project_id=prior.automation_project_id,
        target_base_url=prior.target_base_url,
        actor=user,
        parent_execution_run_id=prior.id,
        environment_name=prior.environment_name,
    )
    await db.commit()
    await db.refresh(execution)
    return await _detail(db, settings, execution)