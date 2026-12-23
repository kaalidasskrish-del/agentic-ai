from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from softwaretestpilot_api.domain.intelligence_enums import (
    FailureCategory,
    FindingAnalysisStatus,
    FindingReviewStatus,
    FindingSeverity,
    IntelligenceRunStatus,
    MetricKind,
)
from softwaretestpilot_api.infrastructure.database import Base


class FailureAnalysisRun(Base):
    __tablename__ = "failure_analysis_runs"
    __table_args__ = (
        UniqueConstraint("workflow_run_id", name="uq_failure_analysis_runs_workflow"),
        Index("ix_failure_analysis_runs_execution", "execution_run_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    execution_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("execution_runs.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[IntelligenceRunStatus] = mapped_column(
        Enum(IntelligenceRunStatus, name="intelligence_run_status", native_enum=False),
        nullable=False,
        server_default=IntelligenceRunStatus.pending.value,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FailureFinding(Base):
    __tablename__ = "failure_findings"
    __table_args__ = (Index("ix_failure_findings_run", "failure_analysis_run_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    finding_stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    failure_analysis_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("failure_analysis_runs.id", ondelete="CASCADE"), nullable=False
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    execution_run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    execution_task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    test_result_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    test_case_stable_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    test_name: Mapped[str] = mapped_column(String(512), nullable=False)
    failure_category: Mapped[FailureCategory] = mapped_column(
        Enum(FailureCategory, name="failure_category", native_enum=False), nullable=False
    )
    severity: Mapped[FindingSeverity] = mapped_column(
        Enum(FindingSeverity, name="finding_severity", native_enum=False), nullable=False
    )
    root_cause_hypothesis: Mapped[str] = mapped_column(Text(), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float(), nullable=False)
    explanation: Mapped[str] = mapped_column(Text(), nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text(), nullable=False)
    analysis_status: Mapped[FindingAnalysisStatus] = mapped_column(
        Enum(FindingAnalysisStatus, name="finding_analysis_status", native_enum=False),
        nullable=False,
    )
    review_status: Mapped[FindingReviewStatus] = mapped_column(
        Enum(FindingReviewStatus, name="finding_review_status", native_enum=False),
        nullable=False,
        server_default=FindingReviewStatus.open.value,
    )
    duplicate_group_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    evidence_refs: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    is_confirmed_defect: Mapped[bool] = mapped_column(Boolean(), nullable=False, server_default="false")
    metadata_json: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class QualityAssessmentRun(Base):
    __tablename__ = "quality_assessment_runs"
    __table_args__ = (Index("ix_quality_assessment_runs_project", "project_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    project_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("project_versions.id", ondelete="SET NULL"), nullable=True
    )
    execution_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("execution_runs.id", ondelete="SET NULL"), nullable=True
    )
    failure_analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("failure_analysis_runs.id", ondelete="SET NULL"), nullable=True
    )
    workflow_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflow_runs.id", ondelete="SET NULL"), nullable=True
    )
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[IntelligenceRunStatus] = mapped_column(
        Enum(IntelligenceRunStatus, name="intelligence_run_status", native_enum=False),
        nullable=False,
        server_default=IntelligenceRunStatus.pending.value,
    )
    reporting_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reporting_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    overall_score: Mapped[float | None] = mapped_column(Float(), nullable=True)
    narrative_summary: Mapped[str | None] = mapped_column(Text(), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    failure_message: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class QualityMetric(Base):
    __tablename__ = "quality_metrics"
    __table_args__ = (Index("ix_quality_metrics_assessment", "quality_assessment_run_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quality_assessment_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("quality_assessment_runs.id", ondelete="CASCADE"), nullable=False
    )
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False)
    definition: Mapped[str] = mapped_column(Text(), nullable=False)
    calculation_method: Mapped[str] = mapped_column(Text(), nullable=False)
    reporting_period: Mapped[str] = mapped_column(String(64), nullable=False)
    value_numeric: Mapped[float | None] = mapped_column(Float(), nullable=True)
    value_text: Mapped[str | None] = mapped_column(String(128), nullable=True)
    completeness: Mapped[float] = mapped_column(Float(), nullable=False, server_default="0")
    metric_kind: Mapped[MetricKind] = mapped_column(
        Enum(MetricKind, name="metric_kind", native_enum=False),
        nullable=False,
        server_default=MetricKind.measured.value,
    )
    source_records: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    explanation: Mapped[str] = mapped_column(Text(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class QualityRecommendation(Base):
    __tablename__ = "quality_recommendations"
    __table_args__ = (Index("ix_quality_recommendations_assessment", "quality_assessment_run_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quality_assessment_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("quality_assessment_runs.id", ondelete="CASCADE"), nullable=False
    )
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    text: Mapped[str] = mapped_column(Text(), nullable=False)
    evidence_refs: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    is_ai_generated: Mapped[bool] = mapped_column(Boolean(), nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class IntelligenceEvent(Base):
    __tablename__ = "intelligence_events"
    __table_args__ = (Index("ix_intelligence_events_project", "project_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text(), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )