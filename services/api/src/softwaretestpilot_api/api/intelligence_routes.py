import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from temporalio.client import Client

from softwaretestpilot_api.api.deps import get_current_user, get_db_session
from softwaretestpilot_api.api.intelligence_schemas import (
    FailureAnalysisDetailResponse,
    FailureAnalysisRunResponse,
    FailureFindingResponse,
    QualityAssessmentDetailResponse,
    QualityAssessmentRunResponse,
    QualityMetricResponse,
    QualityRecommendationResponse,
    StartIntelligenceRequest,
    UpdateFindingReviewRequest,
)
from softwaretestpilot_api.api.workflows_routes import assert_can_read_project, get_temporal_client
from softwaretestpilot_api.application.intelligence_service import (
    create_intelligence_pipeline_for_execution,
    get_failure_analysis_run,
    get_quality_assessment_run,
    list_failure_analysis_runs,
    list_failure_findings,
    list_quality_assessment_runs,
    list_quality_metrics,
    list_quality_recommendations,
    update_finding_review,
)
from softwaretestpilot_api.config import ApiSettings, get_settings
from softwaretestpilot_api.domain.intelligence_enums import FindingReviewStatus
from softwaretestpilot_api.infrastructure.models.entities import User
from softwaretestpilot_api.infrastructure.models.intelligence_entities import (
    FailureAnalysisRun,
    FailureFinding,
)

router = APIRouter(
    prefix="/workspaces/{workspace_id}/projects/{project_id}",
    tags=["intelligence"],
)


def _finding_response(f: FailureFinding) -> FailureFindingResponse:
    return FailureFindingResponse(
        id=f.id,
        finding_stable_id=f.finding_stable_id,
        failure_analysis_run_id=f.failure_analysis_run_id,
        execution_run_id=f.execution_run_id,
        execution_task_id=f.execution_task_id,
        test_result_id=f.test_result_id,
        test_case_stable_id=f.test_case_stable_id,
        test_name=f.test_name,
        failure_category=f.failure_category.value,
        severity=f.severity.value,
        root_cause_hypothesis=f.root_cause_hypothesis,
        confidence_score=f.confidence_score,
        explanation=f.explanation,
        recommended_action=f.recommended_action,
        analysis_status=f.analysis_status.value,
        review_status=f.review_status.value,
        duplicate_group_key=f.duplicate_group_key,
        evidence_refs=f.evidence_refs,
        is_confirmed_defect=f.is_confirmed_defect,
        created_at=f.created_at,
    )


def _analysis_response(row: FailureAnalysisRun) -> FailureAnalysisRunResponse:
    return FailureAnalysisRunResponse(
        id=row.id,
        execution_run_id=row.execution_run_id,
        workflow_run_id=row.workflow_run_id,
        correlation_id=row.correlation_id,
        status=row.status.value,
        started_at=row.started_at,
        completed_at=row.completed_at,
        failure_code=row.failure_code,
        failure_message=row.failure_message,
        created_at=row.created_at,
    )


@router.post("/intelligence/analyze", response_model=FailureAnalysisDetailResponse)
async def start_intelligence_analysis(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    body: StartIntelligenceRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
    temporal: Client = Depends(get_temporal_client),
) -> FailureAnalysisDetailResponse:
    analysis = await create_intelligence_pipeline_for_execution(
        db,
        settings,
        temporal,
        workspace_id=workspace_id,
        project_id=project_id,
        execution_run_id=body.execution_run_id,
        actor=user,
    )
    await db.commit()
    findings = await list_failure_findings(db, failure_analysis_run_id=analysis.id)
    return FailureAnalysisDetailResponse(
        run=_analysis_response(analysis),
        findings=[_finding_response(f) for f in findings],
    )


@router.get("/failure-analyses", response_model=list[FailureAnalysisRunResponse])
async def list_failure_analyses(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[FailureAnalysisRunResponse]:
    await assert_can_read_project(db, workspace_id=workspace_id, project_id=project_id, user_id=user.id)
    rows = await list_failure_analysis_runs(db, workspace_id=workspace_id, project_id=project_id)
    return [_analysis_response(row) for row in rows]


@router.get("/failure-analyses/{failure_analysis_run_id}", response_model=FailureAnalysisDetailResponse)
async def get_failure_analysis_detail(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    failure_analysis_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: ApiSettings = Depends(get_settings),
) -> FailureAnalysisDetailResponse:
    await assert_can_read_project(db, workspace_id=workspace_id, project_id=project_id, user_id=user.id)
    analysis = await get_failure_analysis_run(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        failure_analysis_run_id=failure_analysis_run_id,
    )
    findings = await list_failure_findings(db, failure_analysis_run_id=analysis.id)
    return FailureAnalysisDetailResponse(
        run=_analysis_response(analysis),
        findings=[_finding_response(f) for f in findings],
    )


@router.patch("/failure-findings/{finding_id}", response_model=FailureFindingResponse)
async def patch_finding_review(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    finding_id: uuid.UUID,
    body: UpdateFindingReviewRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> FailureFindingResponse:
    finding = await update_finding_review(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        finding_id=finding_id,
        actor=user,
        review_status=FindingReviewStatus(body.review_status),
    )
    await db.commit()
    return _finding_response(finding)


@router.get("/quality-assessments", response_model=list[QualityAssessmentRunResponse])
async def list_quality_assessments(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> list[QualityAssessmentRunResponse]:
    await assert_can_read_project(db, workspace_id=workspace_id, project_id=project_id, user_id=user.id)
    rows = await list_quality_assessment_runs(db, workspace_id=workspace_id, project_id=project_id)
    return [
        QualityAssessmentRunResponse(
            id=row.id,
            execution_run_id=row.execution_run_id,
            failure_analysis_run_id=row.failure_analysis_run_id,
            correlation_id=row.correlation_id,
            status=row.status.value,
            reporting_period_start=row.reporting_period_start,
            reporting_period_end=row.reporting_period_end,
            overall_score=row.overall_score,
            narrative_summary=row.narrative_summary,
            started_at=row.started_at,
            completed_at=row.completed_at,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get(
    "/quality-assessments/{quality_assessment_run_id}",
    response_model=QualityAssessmentDetailResponse,
)
async def get_quality_assessment_detail(
    workspace_id: uuid.UUID,
    project_id: uuid.UUID,
    quality_assessment_run_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> QualityAssessmentDetailResponse:
    await assert_can_read_project(db, workspace_id=workspace_id, project_id=project_id, user_id=user.id)
    row = await get_quality_assessment_run(
        db,
        workspace_id=workspace_id,
        project_id=project_id,
        quality_assessment_run_id=quality_assessment_run_id,
    )
    metrics = await list_quality_metrics(db, quality_assessment_run_id=row.id)
    recs = await list_quality_recommendations(db, quality_assessment_run_id=row.id)
    return QualityAssessmentDetailResponse(
        run=QualityAssessmentRunResponse(
            id=row.id,
            execution_run_id=row.execution_run_id,
            failure_analysis_run_id=row.failure_analysis_run_id,
            correlation_id=row.correlation_id,
            status=row.status.value,
            reporting_period_start=row.reporting_period_start,
            reporting_period_end=row.reporting_period_end,
            overall_score=row.overall_score,
            narrative_summary=row.narrative_summary,
            started_at=row.started_at,
            completed_at=row.completed_at,
            created_at=row.created_at,
        ),
        metrics=[
            QualityMetricResponse(
                id=m.id,
                metric_key=m.metric_key,
                definition=m.definition,
                calculation_method=m.calculation_method,
                reporting_period=m.reporting_period,
                value_numeric=m.value_numeric,
                value_text=m.value_text,
                completeness=m.completeness,
                metric_kind=m.metric_kind.value,
                explanation=m.explanation,
            )
            for m in metrics
        ],
        recommendations=[
            QualityRecommendationResponse(
                id=r.id,
                priority=r.priority,
                text=r.text,
                evidence_refs=r.evidence_refs,
                is_ai_generated=r.is_ai_generated,
            )
            for r in recs
        ],
    )