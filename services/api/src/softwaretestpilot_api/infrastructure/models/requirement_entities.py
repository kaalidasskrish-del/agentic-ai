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

from softwaretestpilot_api.domain.requirement_enums import RequirementValidationStatus
from softwaretestpilot_api.infrastructure.database import Base


class RequirementRecord(Base):
    __tablename__ = "requirements"
    __table_args__ = (
        UniqueConstraint(
            "project_version_id",
            "stable_id",
            name="uq_requirements_version_stable_id",
        ),
        Index("ix_requirements_workspace_project", "workspace_id", "project_id"),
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
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    source_reference: Mapped[str] = mapped_column(String(512), nullable=False)
    confidence: Mapped[str] = mapped_column(String(16), nullable=False)
    acceptance_criteria: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    dependencies: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    ambiguities: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    validation_status: Mapped[RequirementValidationStatus] = mapped_column(
        Enum(RequirementValidationStatus, name="requirement_validation_status", native_enum=False),
        nullable=False,
        server_default=RequirementValidationStatus.draft.value,
    )
    is_inferred: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
