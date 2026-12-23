from __future__ import annotations

import secrets
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.requirement_analysis_service import (
    ensure_ai_provider_configured,
)
from softwaretestpilot_api.application.test_engineering_service import (
    assert_can_run_test_engineering,
)
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.domain.test_enums import TestReviewStatus
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.entities import Project, User
from softwaretestpilot_api.infrastructure.models.import_entities import ProjectVersion
from softwaretestpilot_api.infrastructure.models.test_entities import TestCaseRecord
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun


async def start_automation_generation_workflow(
    client: Client,
    settings: ApiSettings,
    *,
    workflow_run_id: uuid.UUID,
) -> tuple[str, str]:
    workflow_id = f"automation-generation-{workflow_run_id}"
    handle = await client.start_workflow(
        "AutomationGenerationWorkflow",
        str(workflow_run_id),
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )
    return workflow_id, handle.run_id or ""


async def create_automation_generation_run(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    actor: User,
) -> WorkflowRun:
    await assert_can_run_test_engineering(db, workspace_id=workspace_id, user_id=actor.id)
    ensure_ai_provider_configured(settings)

    project = await db.get(Project, project_id)
    if project is None or project.workspace_id != workspace_id:
        raise ApplicationError("not_found", "Project not found.", 404)

    version = await db.get(ProjectVersion, project_version_id)
    if version is None or version.project_id != project_id:
        raise ApplicationError("not_found", "Project version not found.", 404)

    approved_count = await db.scalar(
        select(func.count())
        .select_from(TestCaseRecord)
        .where(TestCaseRecord.project_version_id == project_version_id)
        .where(TestCaseRecord.review_status == TestReviewStatus.approved)
    )
    if not approved_count:
        raise ApplicationError(
            "approved_tests_required",
            "Approve test cases before automation generation.",
            400,
        )

    active = await db.scalar(
        select(WorkflowRun)
        .where(WorkflowRun.project_version_id == project_version_id)
        .where(WorkflowRun.workflow_type == WorkflowType.automation_generation)
        .where(
            WorkflowRun.status.in_(
                [
                    WorkflowRunStatus.pending,
                    WorkflowRunStatus.running,
                    WorkflowRunStatus.waiting_approval,
                ]
            )
        )
    )
    if active is not None:
        raise ApplicationError(
            "workflow_in_progress",
            "Automation generation is already in progress for this version.",
            409,
        )

    correlation_id = secrets.token_hex(16)
    run = WorkflowRun(
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=project_version_id,
        workflow_type=WorkflowType.automation_generation,
        status=WorkflowRunStatus.pending,
        correlation_id=correlation_id,
    )
    db.add(run)
    await db.flush()

    workflow_id, temporal_run_id = await start_automation_generation_workflow(
        temporal, settings, workflow_run_id=run.id
    )
    run.temporal_workflow_id = workflow_id
    run.temporal_run_id = temporal_run_id
    await db.flush()
    return run


async def signal_automation_approval(
    db: AsyncSession,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    actor: User,
    approve: bool,
) -> WorkflowRun:
    await assert_can_run_test_engineering(db, workspace_id=workspace_id, user_id=actor.id)
    run = await db.get(WorkflowRun, workflow_run_id)
    if (
        run is None
        or run.workspace_id != workspace_id
        or run.project_id != project_id
        or run.workflow_type != WorkflowType.automation_generation
    ):
        raise ApplicationError("not_found", "Workflow run not found.", 404)
    if run.status != WorkflowRunStatus.waiting_approval:
        raise ApplicationError(
            "workflow_not_awaiting_approval",
            "Automation is not awaiting approval.",
            400,
        )
    if run.temporal_workflow_id:
        handle = temporal.get_workflow_handle(run.temporal_workflow_id)
        if approve:
            await handle.signal("approve_automation")
        else:
            await handle.signal("reject_automation")
    await db.refresh(run)
    return run