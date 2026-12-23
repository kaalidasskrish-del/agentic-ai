"""Phase 7 failure analysis and quality intelligence.

Revision ID: 20261223_0009
Revises: 20261223_0008
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261223_0009"
down_revision: str | None = "20261223_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "failure_analysis_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("execution_run_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(length=64), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["execution_run_id"], ["execution_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_run_id", name="uq_failure_analysis_runs_workflow"),
    )
    op.create_index(
        "ix_failure_analysis_runs_execution", "failure_analysis_runs", ["execution_run_id"]
    )

    op.create_table(
        "failure_findings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("finding_stable_id", sa.String(length=32), nullable=False),
        sa.Column("failure_analysis_run_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("execution_run_id", sa.UUID(), nullable=False),
        sa.Column("execution_task_id", sa.UUID(), nullable=True),
        sa.Column("test_result_id", sa.UUID(), nullable=True),
        sa.Column("test_case_stable_id", sa.String(length=32), nullable=True),
        sa.Column("test_name", sa.String(length=512), nullable=False),
        sa.Column("failure_category", sa.String(length=32), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("root_cause_hypothesis", sa.Text(), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("analysis_status", sa.String(length=32), nullable=False),
        sa.Column("review_status", sa.String(length=32), server_default="open", nullable=False),
        sa.Column("duplicate_group_key", sa.String(length=32), nullable=True),
        sa.Column(
            "evidence_refs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("is_confirmed_defect", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["failure_analysis_run_id"], ["failure_analysis_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_failure_findings_run", "failure_findings", ["failure_analysis_run_id"])

    op.create_table(
        "quality_assessment_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("project_version_id", sa.UUID(), nullable=True),
        sa.Column("execution_run_id", sa.UUID(), nullable=True),
        sa.Column("failure_analysis_run_id", sa.UUID(), nullable=True),
        sa.Column("workflow_run_id", sa.UUID(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("reporting_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reporting_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("overall_score", sa.Float(), nullable=True),
        sa.Column("narrative_summary", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_code", sa.String(length=64), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["execution_run_id"], ["execution_runs.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["failure_analysis_run_id"], ["failure_analysis_runs.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["project_version_id"], ["project_versions.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_quality_assessment_runs_project", "quality_assessment_runs", ["project_id"]
    )

    op.create_table(
        "quality_metrics",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("quality_assessment_run_id", sa.UUID(), nullable=False),
        sa.Column("metric_key", sa.String(length=64), nullable=False),
        sa.Column("definition", sa.Text(), nullable=False),
        sa.Column("calculation_method", sa.Text(), nullable=False),
        sa.Column("reporting_period", sa.String(length=64), nullable=False),
        sa.Column("value_numeric", sa.Float(), nullable=True),
        sa.Column("value_text", sa.String(length=128), nullable=True),
        sa.Column("completeness", sa.Float(), server_default="0", nullable=False),
        sa.Column("metric_kind", sa.String(length=32), server_default="measured", nullable=False),
        sa.Column(
            "source_records",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["quality_assessment_run_id"],
            ["quality_assessment_runs.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_quality_metrics_assessment", "quality_metrics", ["quality_assessment_run_id"]
    )

    op.create_table(
        "quality_recommendations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("quality_assessment_run_id", sa.UUID(), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column(
            "evidence_refs",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("is_ai_generated", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["quality_assessment_run_id"],
            ["quality_assessment_runs.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_quality_recommendations_assessment",
        "quality_recommendations",
        ["quality_assessment_run_id"],
    )

    op.create_table(
        "intelligence_events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_intelligence_events_project", "intelligence_events", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_intelligence_events_project", table_name="intelligence_events")
    op.drop_table("intelligence_events")
    op.drop_index("ix_quality_recommendations_assessment", table_name="quality_recommendations")
    op.drop_table("quality_recommendations")
    op.drop_index("ix_quality_metrics_assessment", table_name="quality_metrics")
    op.drop_table("quality_metrics")
    op.drop_index("ix_quality_assessment_runs_project", table_name="quality_assessment_runs")
    op.drop_table("quality_assessment_runs")
    op.drop_index("ix_failure_findings_run", table_name="failure_findings")
    op.drop_table("failure_findings")
    op.drop_index("ix_failure_analysis_runs_execution", table_name="failure_analysis_runs")
    op.drop_table("failure_analysis_runs")