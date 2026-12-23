from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from softwaretestpilot_api.domain.test_enums import (
    TestDatasetKind,
    TestDerivation,
    TestReviewStatus,
)
from softwaretestpilot_api.infrastructure.database import Base


class TestSuite(Base):
    __tablename__ = "test_suites"
    __table_args__ = (
        UniqueConstraint(
            "workflow_run_id",
            "stable_id",
            name="uq_test_suites_run_stable_id",
        ),
        Index("ix_test_suites_version", "project_version_id"),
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
    stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TestScenario(Base):
    __tablename__ = "test_scenarios"
    __table_args__ = (
        UniqueConstraint(
            "workflow_run_id",
            "stable_id",
            name="uq_test_scenarios_run_stable_id",
        ),
        Index("ix_test_scenarios_suite", "test_suite_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    test_suite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    requirement_stable_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TestCaseRecord(Base):
    __tablename__ = "test_cases"
    __table_args__ = (
        UniqueConstraint(
            "workflow_run_id",
            "stable_id",
            name="uq_test_cases_run_stable_id",
        ),
        Index("ix_test_cases_version", "project_version_id"),
        Index("ix_test_cases_scenario", "test_scenario_id"),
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
    test_suite_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_suites.id", ondelete="CASCADE"), nullable=False
    )
    test_scenario_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_scenarios.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    design_execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False
    )
    stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    test_type: Mapped[str] = mapped_column(String(40), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    preconditions: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    steps: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    expected_result: Mapped[str] = mapped_column(Text, nullable=False)
    automation_suitability: Mapped[str] = mapped_column(String(32), nullable=False)
    derivation: Mapped[TestDerivation] = mapped_column(
        Enum(TestDerivation, name="test_derivation", native_enum=False),
        nullable=False,
    )
    is_inferred: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    ambiguous_requirement_flags: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    review_status: Mapped[TestReviewStatus] = mapped_column(
        Enum(TestReviewStatus, name="test_review_status", native_enum=False),
        nullable=False,
        server_default=TestReviewStatus.pending_review.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class RequirementTestMapping(Base):
    __tablename__ = "requirement_test_mappings"
    __table_args__ = (
        UniqueConstraint(
            "requirement_id",
            "test_case_id",
            name="uq_requirement_test_mappings_pair",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("requirements.id", ondelete="CASCADE"), nullable=False
    )
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False
    )
    requirement_stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    test_case_stable_id: Mapped[str] = mapped_column(String(32), nullable=False)


class TestDataset(Base):
    __tablename__ = "test_datasets"
    __table_args__ = (
        UniqueConstraint(
            "workflow_run_id",
            "stable_id",
            name="uq_test_datasets_run_stable_id",
        ),
        Index("ix_test_datasets_case", "test_case_id"),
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
    test_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False
    )
    workflow_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workflow_runs.id", ondelete="CASCADE"), nullable=False
    )
    data_execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("agent_executions.id", ondelete="CASCADE"), nullable=False
    )
    stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    test_case_stable_id: Mapped[str] = mapped_column(String(32), nullable=False)
    requirement_stable_ids: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    dataset_kind: Mapped[TestDatasetKind] = mapped_column(
        Enum(TestDatasetKind, name="test_dataset_kind", native_enum=False),
        nullable=False,
    )
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    deterministic_seed: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    is_inferred: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )