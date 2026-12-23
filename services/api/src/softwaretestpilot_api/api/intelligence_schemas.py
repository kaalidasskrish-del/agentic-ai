import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class StartIntelligenceRequest(BaseModel):
    execution_run_id: uuid.UUID


class FailureAnalysisRunResponse(BaseModel):
    id: uuid.UUID
    execution_run_id: uuid.UUID
    workflow_run_id: uuid.UUID
    correlation_id: str
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    failure_code: str | None
    failure_message: str | None
    created_at: datetime


class FailureFindingResponse(BaseModel):
    id: uuid.UUID
    finding_stable_id: str
    failure_analysis_run_id: uuid.UUID
    execution_run_id: uuid.UUID
    execution_task_id: uuid.UUID | None
    test_result_id: uuid.UUID | None
    test_case_stable_id: str | None
    test_name: str
    failure_category: str
    severity: str
    root_cause_hypothesis: str
    confidence_score: float
    explanation: str
    recommended_action: str
    analysis_status: str
    review_status: str
    duplicate_group_key: str | None
    evidence_refs: list
    is_confirmed_defect: bool
    created_at: datetime


class FailureAnalysisDetailResponse(BaseModel):
    run: FailureAnalysisRunResponse
    findings: list[FailureFindingResponse]


class UpdateFindingReviewRequest(BaseModel):
    review_status: str = Field(pattern="^(open|accepted|rejected|resolved)$")


class QualityAssessmentRunResponse(BaseModel):
    id: uuid.UUID
    execution_run_id: uuid.UUID | None
    failure_analysis_run_id: uuid.UUID | None
    correlation_id: str
    status: str
    reporting_period_start: datetime | None
    reporting_period_end: datetime | None
    overall_score: float | None
    narrative_summary: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class QualityMetricResponse(BaseModel):
    id: uuid.UUID
    metric_key: str
    definition: str
    calculation_method: str
    reporting_period: str
    value_numeric: float | None
    value_text: str | None
    completeness: float
    metric_kind: str
    explanation: str


class QualityRecommendationResponse(BaseModel):
    id: uuid.UUID
    priority: str
    text: str
    evidence_refs: list
    is_ai_generated: bool


class QualityAssessmentDetailResponse(BaseModel):
    run: QualityAssessmentRunResponse
    metrics: list[QualityMetricResponse]
    recommendations: list[QualityRecommendationResponse]