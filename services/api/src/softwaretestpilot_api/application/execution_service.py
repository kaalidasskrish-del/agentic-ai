from __future__ import annotations

import hashlib
import secrets
import uuid
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.test_engineering_service import (
    assert_can_run_test_engineering,
)
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.domain.automation_enums import AutomationProjectStatus
from softwaretestpilot_api.domain.execution_enums import ExecutionRunStatus
from softwaretestpilot_api.domain.workflow_enums import (
    WorkflowRunStatus,
    WorkflowTaskStatus,
    WorkflowType,
)
from softwaretestpilot_api.infrastructure.models.automation_entities import AutomationProject
from softwaretestpilot_api.infrastructure.models.entities import Project, User
from softwaretestpilot_api.infrastructure.models.execution_entities import (
    ExecutionArtifact,
    ExecutionEvent,
    ExecutionRun,
    ExecutionTask,
    ExecutionTestResult,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun, WorkflowTask


async def start_test_execution_workflow(
    client: Client,
    settings: ApiSettings,
    *,
    workflow_run_id: uuid.UUID,
) -> tuple[str, str]:
    workflow_id = f"test-execution-{workflow_run_id}"
    handle = await client.start_workflow(
        "TestExecutionWorkflow",
        str(workflow_run_id),
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )
    return workflow_id, handle.run_id or ""


def _normalize_idempotency_key(
    *,
    automation_project_id: uuid.UUID,
    target_base_url: str,
    explicit: str | None,
    parent_execution_run_id: uuid.UUID | None,
) -> str:
    if explicit:
        return explicit[:128]
    base = f"{automation_project_id}:{target_base_url.rstrip('/')}"
    if parent_execution_run_id:
        base = f"{base}:rerun:{parent_execution_run_id}:{secrets.token_hex(8)}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


async def create_execution_run(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    automation_project_id: uuid.UUID,
    target_base_url: str,
    actor: User,
    idempotency_key: str | None = None,
    parent_execution_run_id: uuid.UUID | None = None,
    environment_name: str = "default",
) -> ExecutionRun:
    await assert_can_run_test_engineering(db, workspace_id=workspace_id, user_id=actor.id)

    parsed = urlparse(target_base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ApplicationError(
            "invalid_target_url",
            "Execution target must be an absolute http(s) URL.",
            400,
        )

    project = await db.get(Project, project_id)
    if project is None or project.workspace_id != workspace_id:
        raise ApplicationError("not_found", "Project not found.", 404)

    automation = await db.get(AutomationProject, automation_project_id)
    if (
        automation is None
        or automation.workspace_id != workspace_id
        or automation.project_id != project_id
    ):
        raise ApplicationError("not_found", "Automation project not found.", 404)
    if automation.status != AutomationProjectStatus.approved:
        raise ApplicationError(
            "automation_not_approved",
            "Only approved automation projects can be executed.",
            400,
        )

    key = _normalize_idempotency_key(
        automation_project_id=automation_project_id,
        target_base_url=target_base_url,
        explicit=idempotency_key,
        parent_execution_run_id=parent_execution_run_id,
    )
    existing = await db.scalar(
        select(ExecutionRun).where(
            ExecutionRun.workspace_id == workspace_id,
            ExecutionRun.idempotency_key == key,
        )
    )
    if existing is not None:
        return existing

    correlation_id = secrets.token_hex(16)
    wf = WorkflowRun(
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=automation.project_version_id,
        workflow_type=WorkflowType.test_execution,
        status=WorkflowRunStatus.pending,
        correlation_id=correlation_id,
    )
    db.add(wf)
    await db.flush()

    db.add(
        WorkflowTask(
            workflow_run_id=wf.id,
            task_key="execute_tests",
            status=WorkflowTaskStatus.pending,
        )
    )

    execution = ExecutionRun(
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=automation.project_version_id,
        automation_project_id=automation_project_id,
        workflow_run_id=wf.id,
        parent_execution_run_id=parent_execution_run_id,
        correlation_id=correlation_id,
        idempotency_key=key,
        target_base_url=target_base_url.rstrip("/"),
        environment_name=environment_name,
        status=ExecutionRunStatus.pending,
        runner_mode=settings.execution_runner_mode,
    )
    db.add(execution)
    await db.flush()

    workflow_id, temporal_run_id = await start_test_execution_workflow(
        temporal, settings, workflow_run_id=wf.id
    )
    wf.temporal_workflow_id = workflow_id
    wf.temporal_run_id = temporal_run_id
    execution.temporal_workflow_id = workflow_id
    await db.flush()
    return execution


async def cancel_execution_run(
    db: AsyncSession,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    execution_run_id: uuid.UUID,
    actor: User,
) -> ExecutionRun:
    await assert_can_run_test_engineering(db, workspace_id=workspace_id, user_id=actor.id)
    execution = await db.scalar(
        select(ExecutionRun)
        .where(ExecutionRun.id == execution_run_id)
        .where(ExecutionRun.workspace_id == workspace_id)
        .where(ExecutionRun.project_id == project_id)
    )
    if execution is None:
        raise ApplicationError("not_found", "Execution run not found.", 404)
    if execution.status not in {ExecutionRunStatus.pending, ExecutionRunStatus.running}:
        raise ApplicationError("execution_not_active", "Execution is not active.", 400)
    if execution.temporal_workflow_id:
        handle = temporal.get_workflow_handle(execution.temporal_workflow_id)
        await handle.signal("cancel_execution")
    await db.refresh(execution)
    return execution


async def get_execution_run(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    execution_run_id: uuid.UUID,
) -> ExecutionRun:
    execution = await db.scalar(
        select(ExecutionRun)
        .where(ExecutionRun.id == execution_run_id)
        .where(ExecutionRun.workspace_id == workspace_id)
        .where(ExecutionRun.project_id == project_id)
    )
    if execution is None:
        raise ApplicationError("not_found", "Execution run not found.", 404)
    return execution


async def list_execution_runs(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    limit: int = 50,
) -> list[ExecutionRun]:
    rows = (
        await db.scalars(
            select(ExecutionRun)
            .where(ExecutionRun.workspace_id == workspace_id)
            .where(ExecutionRun.project_id == project_id)
            .order_by(ExecutionRun.created_at.desc())
            .limit(limit)
        )
    ).all()
    return list(rows)


async def list_execution_tasks(
    db: AsyncSession, execution_run_id: uuid.UUID
) -> list[ExecutionTask]:
    return list(
        (
            await db.scalars(
                select(ExecutionTask)
                .where(ExecutionTask.execution_run_id == execution_run_id)
                .order_by(ExecutionTask.sequence)
            )
        ).all()
    )


async def list_test_results(
    db: AsyncSession, execution_run_id: uuid.UUID
) -> list[ExecutionTestResult]:
    return list(
        (
            await db.scalars(
                select(ExecutionTestResult)
                .where(ExecutionTestResult.execution_run_id == execution_run_id)
                .order_by(ExecutionTestResult.created_at)
            )
        ).all()
    )


async def list_execution_events(
    db: AsyncSession, execution_run_id: uuid.UUID
) -> list[ExecutionEvent]:
    return list(
        (
            await db.scalars(
                select(ExecutionEvent)
                .where(ExecutionEvent.execution_run_id == execution_run_id)
                .order_by(ExecutionEvent.created_at)
            )
        ).all()
    )


async def list_execution_artifacts(
    db: AsyncSession, execution_run_id: uuid.UUID
) -> list[ExecutionArtifact]:
    return list(
        (
            await db.scalars(
                select(ExecutionArtifact)
                .where(ExecutionArtifact.execution_run_id == execution_run_id)
                .order_by(ExecutionArtifact.created_at)
            )
        ).all()
    )