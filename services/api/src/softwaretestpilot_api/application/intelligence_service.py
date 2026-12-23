from __future__ import annotations

import secrets
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.application.errors import ApplicationError
from softwaretestpilot_api.application.test_engineering_service import (
    assert_can_run_test_engineering,
)
from softwaretestpilot_api.config import ApiSettings
from softwaretestpilot_api.domain.execution_enums import ExecutionRunStatus
from softwaretestpilot_api.domain.intelligence_enums import (
    FindingReviewStatus,
    IntelligenceRunStatus,
)
from softwaretestpilot_api.domain.workflow_enums import WorkflowRunStatus, WorkflowType
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.execution_entities import ExecutionRun
from softwaretestpilot_api.infrastructure.models.intelligence_entities import (
    FailureAnalysisRun,
    FailureFinding,
    QualityAssessmentRun,
    QualityMetric,
    QualityRecommendation,
)
from softwaretestpilot_api.infrastructure.models.workflow_entities import WorkflowRun


async def start_intelligence_workflow(
    client: Client,
    settings: ApiSettings,
    *,
    workflow_run_id: uuid.UUID,
) -> tuple[str, str]:
    workflow_id = f"intelligence-pipeline-{workflow_run_id}"
    handle = await client.start_workflow(
        "IntelligencePipelineWorkflow",
        str(workflow_run_id),
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )
    return workflow_id, handle.run_id or ""


async def create_intelligence_pipeline_for_execution(
    db: AsyncSession,
    settings: ApiSettings,
    temporal: Client,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    execution_run_id: uuid.UUID,
    actor: User,
) -> FailureAnalysisRun:
    await assert_can_run_test_engineering(db, workspace_id=workspace_id, user_id=actor.id)
    execution = await db.scalar(
        select(ExecutionRun)
        .where(ExecutionRun.id == execution_run_id)
        .where(ExecutionRun.workspace_id == workspace_id)
        .where(ExecutionRun.project_id == project_id)
    )
    if execution is None:
        raise ApplicationError("not_found", "Execution run not found.", 404)
    if execution.status not in {ExecutionRunStatus.completed, ExecutionRunStatus.failed}:
        raise ApplicationError(
            "execution_not_finished",
            "Intelligence pipeline requires a finished execution.",
            400,
        )

    existing = await db.scalar(
        select(FailureAnalysisRun).where(FailureAnalysisRun.execution_run_id == execution.id)
    )
    if existing is not None:
        wf = await db.get(WorkflowRun, existing.workflow_run_id)
        if (
            wf is not None
            and wf.temporal_workflow_id is None
            and existing.status
            in {IntelligenceRunStatus.pending, IntelligenceRunStatus.running}
        ):
            workflow_id, temporal_run_id = await start_intelligence_workflow(
                temporal, settings, workflow_run_id=wf.id
            )
            wf.temporal_workflow_id = workflow_id
            wf.temporal_run_id = temporal_run_id
        return existing

    correlation = secrets.token_hex(16)
    wf = WorkflowRun(
        workspace_id=workspace_id,
        project_id=project_id,
        project_version_id=execution.project_version_id,
        workflow_type=WorkflowType.post_execution_intelligence,
        status=WorkflowRunStatus.pending,
        correlation_id=f"intel-{correlation}",
    )
    db.add(wf)
    await db.flush()

    analysis = FailureAnalysisRun(
        workspace_id=workspace_id,
        project_id=project_id,
        execution_run_id=execution.id,
        workflow_run_id=wf.id,
        correlation_id=wf.correlation_id,
        status=IntelligenceRunStatus.pending,
    )
    db.add(analysis)
    await db.flush()
    db.add(
        QualityAssessmentRun(
            workspace_id=workspace_id,
            project_id=project_id,
            project_version_id=execution.project_version_id,
            execution_run_id=execution.id,
            failure_analysis_run_id=analysis.id,
            workflow_run_id=wf.id,
            correlation_id=wf.correlation_id,
            status=IntelligenceRunStatus.pending,
        )
    )
    await db.flush()
    workflow_id, temporal_run_id = await start_intelligence_workflow(
        temporal, settings, workflow_run_id=wf.id
    )
    wf.temporal_workflow_id = workflow_id
    wf.temporal_run_id = temporal_run_id
    return analysis


async def get_failure_analysis_run(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    failure_analysis_run_id: uuid.UUID,
) -> FailureAnalysisRun:
    row = await db.scalar(
        select(FailureAnalysisRun)
        .where(FailureAnalysisRun.id == failure_analysis_run_id)
        .where(FailureAnalysisRun.workspace_id == workspace_id)
        .where(FailureAnalysisRun.project_id == project_id)
    )
    if row is None:
        raise ApplicationError("not_found", "Failure analysis run not found.", 404)
    return row


async def list_failure_analysis_runs(
    db: AsyncSession, *, workspace_id: uuid.UUID, project_id: uuid.UUID, limit: int = 50
) -> list[FailureAnalysisRun]:
    return list(
        (
            await db.scalars(
                select(FailureAnalysisRun)
                .where(FailureAnalysisRun.workspace_id == workspace_id)
                .where(FailureAnalysisRun.project_id == project_id)
                .order_by(FailureAnalysisRun.created_at.desc())
                .limit(limit)
            )
        ).all()
    )


async def list_failure_findings(
    db: AsyncSession, *, failure_analysis_run_id: uuid.UUID
) -> list[FailureFinding]:
    return list(
        (
            await db.scalars(
                select(FailureFinding)
                .where(FailureFinding.failure_analysis_run_id == failure_analysis_run_id)
                .order_by(FailureFinding.created_at)
            )
        ).all()
    )


async def get_failure_finding(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    finding_id: uuid.UUID,
) -> FailureFinding:
    row = await db.scalar(
        select(FailureFinding)
        .where(FailureFinding.id == finding_id)
        .where(FailureFinding.workspace_id == workspace_id)
        .where(FailureFinding.project_id == project_id)
    )
    if row is None:
        raise ApplicationError("not_found", "Failure finding not found.", 404)
    return row


async def update_finding_review(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    finding_id: uuid.UUID,
    actor: User,
    review_status: FindingReviewStatus,
) -> FailureFinding:
    await assert_can_run_test_engineering(db, workspace_id=workspace_id, user_id=actor.id)
    finding = await get_failure_finding(
        db, workspace_id=workspace_id, project_id=project_id, finding_id=finding_id
    )
    finding.review_status = review_status
    return finding


async def list_quality_assessment_runs(
    db: AsyncSession, *, workspace_id: uuid.UUID, project_id: uuid.UUID, limit: int = 50
) -> list[QualityAssessmentRun]:
    return list(
        (
            await db.scalars(
                select(QualityAssessmentRun)
                .where(QualityAssessmentRun.workspace_id == workspace_id)
                .where(QualityAssessmentRun.project_id == project_id)
                .order_by(QualityAssessmentRun.created_at.desc())
                .limit(limit)
            )
        ).all()
    )


async def get_quality_assessment_run(
    db: AsyncSession,
    *,
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    quality_assessment_run_id: uuid.UUID,
) -> QualityAssessmentRun:
    row = await db.scalar(
        select(QualityAssessmentRun)
        .where(QualityAssessmentRun.id == quality_assessment_run_id)
        .where(QualityAssessmentRun.workspace_id == workspace_id)
        .where(QualityAssessmentRun.project_id == project_id)
    )
    if row is None:
        raise ApplicationError("not_found", "Quality assessment not found.", 404)
    return row


async def list_quality_metrics(
    db: AsyncSession, *, quality_assessment_run_id: uuid.UUID
) -> list[QualityMetric]:
    return list(
        (
            await db.scalars(
                select(QualityMetric)
                .where(QualityMetric.quality_assessment_run_id == quality_assessment_run_id)
                .order_by(QualityMetric.metric_key)
            )
        ).all()
    )


async def list_quality_recommendations(
    db: AsyncSession, *, quality_assessment_run_id: uuid.UUID
) -> list[QualityRecommendation]:
    return list(
        (
            await db.scalars(
                select(QualityRecommendation).where(
                    QualityRecommendation.quality_assessment_run_id
                    == quality_assessment_run_id
                )
            )
        ).all()
    )