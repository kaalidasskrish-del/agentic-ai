from __future__ import annotations

import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.workspace_service import require_membership
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.domain.permissions import PROJECT_UPDATE, has_role
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.entities import Project, User
from softwaretestpilot_api.infrastructure.models.import_entities import (
    DiscoveryJob,
    ProjectVersion,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun
from softwaretestpilot_shared.ai import build_ai_provider, provider_status


async def assert_can_analyze_requirements(
    db: AsyncSession, *, workspace_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    membership = await require_membership(db, workspace_id=workspace_id, user_id=user_id)
    if not has_role(membership.role, PROJECT_UPDATE):
        raise ApplicationError("forbidden", "You are not allowed to run requirement analysis.", 403)


def ensure_ai_provider_configured(settings: ApiSettings) -> None:
    config = settings.ai_provider_config()
    if config.provider == "none" or not config.openai_api_key:
        return
    status = provider_status(config)
    if not status["configured"]:
        raise ApplicationError(
            "ai_not_configured",
            "No AI provider is configured. Set STP_AI_PROVIDER=openai and STP_OPENAI_API_KEY.",
            503,
        )
    try:
        build_ai_provider(config)
    except Exception as exc:
        raise ApplicationError(
            "ai_not_configured",
            str(exc),
            503,
        ) from exc


async def start_requirement_analysis_workflow(
    client: Client,
    settings: ApiSettings,
    *,
    workflow_run_id: uuid.UUID,
) -> tuple[str, str]:
    workflow_id = f"requirement-analysis-{workflow_run_id}"
    handle = await client.start_workflow(
        "RequirementAnalysisWorkflow",
        str(workflow_run_id),
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )
    return workflow_id, handle.run_id or ""


async def create_requirement_analysis_run(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    project_version_id: uuid.UUID,
    actor: User,
) -> WorkflowRun:
    await assert_can_analyze_requirements(db, workspace_id=workspace_id, user_id=actor.id)
    ensure_ai_provider_configured(settings)

    project = await db.get(Project, project_id)
    if project is None or project.workspace_id != workspace_id:
        raise ApplicationError("not_found", "Project not found.", 404)

    version = await db.get(ProjectVersion, project_version_id)
    if version is None or version.project_id != project_id:
        raise ApplicationError("not_found", "Project version not found.", 404)

    job = await db.scalar(select(DiscoveryJob).where(DiscoveryJob.project_version_id == version.id))
    if job is None:
        raise ApplicationError(
            "discovery_required",
            "Run project discovery before requirement analysis.",
            400,
        )

    active = await db.scalar(
        select(WorkflowRun)
        .where(WorkflowRun.project_version_id == project_version_id)
        .where(WorkflowRun.workflow_type == WorkflowType.requirement_analysis)
        .where(WorkflowRun.status.in_([WorkflowRunStatus.pending, WorkflowRunStatus.running]))
    )
    if active is not None:
        raise ApplicationError(
            "workflow_in_progress",
            "Requirement analysis is already running for this version.",
            409,
        )

    correlation_id = secrets.token_hex(16)
    run = WorkflowRun(
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=project_version_id,
        workflow_type=WorkflowType.requirement_analysis,
        status=WorkflowRunStatus.pending,
        correlation_id=correlation_id,
    )
    db.add(run)
    await db.flush()

    workflow_id, temporal_run_id = await start_requirement_analysis_workflow(
        temporal, settings, workflow_run_id=run.id
    )
    run.temporal_workflow_id = workflow_id
    run.temporal_run_id = temporal_run_id
    await db.flush()
    return run


async def retry_requirement_analysis(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    workflow_run_id: uuid.UUID,
    actor: User,
) -> WorkflowRun:
    await assert_can_analyze_requirements(db, workspace_id=workspace_id, user_id=actor.id)
    ensure_ai_provider_configured(settings)

    run = await db.get(WorkflowRun, workflow_run_id)
    if (
        run is None
        or run.workspace_id != workspace_id
        or run.project_id != project_id
        or run.workflow_type != WorkflowType.requirement_analysis
    ):
        raise ApplicationError("not_found", "Workflow run not found.", 404)
    if run.status not in (WorkflowRunStatus.failed, WorkflowRunStatus.cancelled):
        raise ApplicationError(
            "workflow_not_retryable",
            "Only failed or cancelled runs can be retried.",
            400,
        )

    correlation_id = secrets.token_hex(16)
    new_run = WorkflowRun(
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=run.project_version_id,
        workflow_type=WorkflowType.requirement_analysis,
        status=WorkflowRunStatus.pending,
        correlation_id=correlation_id,
    )
    db.add(new_run)
    await db.flush()

    workflow_id, temporal_run_id = await start_requirement_analysis_workflow(
        temporal, settings, workflow_run_id=new_run.id
    )
    new_run.temporal_workflow_id = workflow_id
    new_run.temporal_run_id = temporal_run_id
    await db.flush()
    return new_run
