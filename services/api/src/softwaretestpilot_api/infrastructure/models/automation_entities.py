from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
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

from softwaretestpilot_api.domain.automation_enums import (
    AutomationApprovalStatus,
    AutomationArtifactType,
    AutomationProjectStatus,
)
from softwaretestpilot_api.infrastructure.database import Base


class AutomationProject(Base):
    __tablename__ = "automation_projects"
    __table_args__ = (
        UniqueConstraint("workflow_run_id", name="uq_automation_projects_workflow_run"),
        Index("ix_automation_projects_version", "project_version_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    project_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("project_versions.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    agent_execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False
    )
    strategy_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_frameworks: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    uncertainties: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    status: Mapped[AutomationProjectStatus] = mapped_column(
        Enum(AutomationProjectStatus, name="automation_project_status", native_enum=False),
        nullable=False,
        server_default=AutomationProjectStatus.draft.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AutomationArtifact(Base):
    __tablename__ = "automation_artifacts"
    __table_args__ = (
        UniqueConstraint(
            "automation_project_id",
            "path",
            "version",
            name="uq_automation_artifacts_path_version",
        ),
        Index("ix_automation_artifacts_project", "automation_project_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    automation_project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("automation_projects.id", ondelete="CASCADE"), nullable=False
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    path: Mapped[str] = mapped_column(String(512), nullable=False)
    artifact_type: Mapped[AutomationArtifactType] = mapped_column(
        Enum(AutomationArtifactType, name="automation_artifact_type", native_enum=False),
        nullable=False,
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    approval_status: Mapped[AutomationApprovalStatus] = mapped_column(
        Enum(AutomationApprovalStatus, name="automation_approval_status", native_enum=False),
        nullable=False,
        server_default=AutomationApprovalStatus.draft.value,
    )
    depends_on_paths: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AutomationValidationResult(Base):
    __tablename__ = "automation_validation_results"
    __table_args__ = (Index("ix_automation_validation_artifact", "automation_artifact_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    automation_artifact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("automation_artifacts.id", ondelete="CASCADE"),
        nullable=False,
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    errors: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    warnings: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TestCaseScriptMapping(Base):
    __tablename__ = "test_case_script_mappings"
    __table_args__ = (
        UniqueConstraint(
            "test_case_id",
            "automation_artifact_id",
            name="uq_test_case_script_mappings_pair",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False
    )
    automation_artifact_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("automation_artifacts.id", ondelete="CASCADE"),
        nullable=False,
    )
    test_case_stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    artifact_path: Mapped[str] = mapped_column(String(512), nullable=False)
