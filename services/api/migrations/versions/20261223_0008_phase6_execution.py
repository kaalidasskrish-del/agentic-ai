"""Phase 6 test execution runs, tasks, results, and evidence.

Revision ID: 20261223_0008
Revises: 20261223_0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261223_0008"
down_revision: str | None = "20261223_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "execution_runs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("project_version_id", sa.UUID(), nullable=False),
        sa.Column("automation_project_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("parent_execution_run_id", sa.UUID(), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("temporal_workflow_id", sa.String(length=255), nullable=True),
        sa.Column("target_base_url", sa.String(length=2048), nullable=False),
        sa.Column("environment_name", sa.String(length=64), server_default="default", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("error_class", sa.String(length=32), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("runner_mode", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["automation_project_id"], ["automation_projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_execution_run_id"], ["execution_runs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_version_id"], ["project_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_run_id", name="uq_execution_runs_workflow_run"),
        sa.UniqueConstraint("workspace_id", "idempotency_key", name="uq_execution_runs_idempotency"),
    )
    op.create_index("ix_execution_runs_project", "execution_runs", ["project_id"])
    op.create_index(
        "ix_execution_runs_automation_project", "execution_runs", ["automation_project_id"]
    )

    op.create_table(
        "execution_tasks",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("execution_run_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("automation_artifact_id", sa.UUID(), nullable=False),
        sa.Column("task_kind", sa.String(length=32), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("artifact_path", sa.String(length=512), nullable=False),
        sa.Column("artifact_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_class", sa.String(length=32), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["automation_artifact_id"], ["automation_artifacts.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["execution_run_id"], ["execution_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("execution_run_id", "sequence", name="uq_execution_tasks_sequence"),
    )
    op.create_index("ix_execution_tasks_run", "execution_tasks", ["execution_run_id"])

    op.create_table(
        "test_results",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("execution_run_id", sa.UUID(), nullable=False),
        sa.Column("execution_task_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("test_case_id", sa.UUID(), nullable=True),
        sa.Column("test_case_stable_id", sa.String(length=32), nullable=True),
        sa.Column("automation_artifact_id", sa.UUID(), nullable=False),
        sa.Column("test_name", sa.String(length=512), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_class", sa.String(length=32), nullable=True),
        sa.Column("failure_message", sa.Text(), nullable=True),
        sa.Column("output_excerpt", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["execution_run_id"], ["execution_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_task_id"], ["execution_tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_case_id"], ["test_cases.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_test_results_run", "test_results", ["execution_run_id"])
    op.create_index("ix_test_results_task", "test_results", ["execution_task_id"])

    op.create_table(
        "execution_events",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("execution_run_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("payload", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["execution_run_id"], ["execution_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_execution_events_run", "execution_events", ["execution_run_id", "created_at"]
    )

    op.create_table(
        "execution_artifacts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("execution_run_id", sa.UUID(), nullable=False),
        sa.Column("execution_task_id", sa.UUID(), nullable=True),
        sa.Column("test_result_id", sa.UUID(), nullable=True),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("evidence_type", sa.String(length=48), nullable=False),
        sa.Column("silo_key", sa.String(length=1024), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["execution_run_id"], ["execution_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["execution_task_id"], ["execution_tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["test_result_id"], ["test_results.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_execution_artifacts_run", "execution_artifacts", ["execution_run_id"])
    op.create_index("ix_execution_artifacts_result", "execution_artifacts", ["test_result_id"])


def downgrade() -> None:
    op.drop_index("ix_execution_artifacts_result", table_name="execution_artifacts")
    op.drop_index("ix_execution_artifacts_run", table_name="execution_artifacts")
    op.drop_table("execution_artifacts")
    op.drop_index("ix_execution_events_run", table_name="execution_events")
    op.drop_table("execution_events")
    op.drop_index("ix_test_results_task", table_name="test_results")
    op.drop_index("ix_test_results_run", table_name="test_results")
    op.drop_table("test_results")
    op.drop_index("ix_execution_tasks_run", table_name="execution_tasks")
    op.drop_table("execution_tasks")
    op.drop_index("ix_execution_runs_automation_project", table_name="execution_runs")
    op.drop_index("ix_execution_runs_project", table_name="execution_runs")
    op.drop_table("execution_runs")