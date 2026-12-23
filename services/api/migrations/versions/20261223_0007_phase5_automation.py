"""Phase 5 automation projects and artifacts.

Revision ID: 20261223_0007
Revises: 20261223_0006
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261223_0007"
down_revision: str | None = "20261223_0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "automation_projects",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("project_version_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("agent_execution_id", sa.UUID(), nullable=False),
        sa.Column("strategy_summary", sa.Text(), nullable=True),
        sa.Column("target_frameworks", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("uncertainties", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="draft", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["agent_execution_id"], ["agent_executions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_version_id"], ["project_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_run_id", name="uq_automation_projects_workflow_run"),
    )
    op.create_index(
        "ix_automation_projects_version", "automation_projects", ["project_version_id"]
    )

    op.create_table(
        "automation_artifacts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("automation_project_id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("path", sa.String(length=512), nullable=False),
        sa.Column("artifact_type", sa.String(length=40), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("approval_status", sa.String(length=32), server_default="draft", nullable=False),
        sa.Column("depends_on_paths", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["automation_project_id"], ["automation_projects.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "automation_project_id",
            "path",
            "version",
            name="uq_automation_artifacts_path_version",
        ),
    )
    op.create_index("ix_automation_artifacts_project", "automation_artifacts", ["automation_project_id"])

    op.create_table(
        "automation_validation_results",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("automation_artifact_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("errors", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("warnings", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["automation_artifact_id"], ["automation_artifacts.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_automation_validation_artifact",
        "automation_validation_results",
        ["automation_artifact_id"],
    )

    op.create_table(
        "test_case_script_mappings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("test_case_id", sa.UUID(), nullable=False),
        sa.Column("automation_artifact_id", sa.UUID(), nullable=False),
        sa.Column("test_case_stable_id", sa.String(length=32), nullable=False),
        sa.Column("artifact_path", sa.String(length=512), nullable=False),
        sa.ForeignKeyConstraint(["automation_artifact_id"], ["automation_artifacts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_case_id"], ["test_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "test_case_id",
            "automation_artifact_id",
            name="uq_test_case_script_mappings_pair",
        ),
    )


def downgrade() -> None:
    op.drop_table("test_case_script_mappings")
    op.drop_index("ix_automation_validation_artifact", table_name="automation_validation_results")
    op.drop_table("automation_validation_results")
    op.drop_index("ix_automation_artifacts_project", table_name="automation_artifacts")
    op.drop_table("automation_artifacts")
    op.drop_index("ix_automation_projects_version", table_name="automation_projects")
    op.drop_table("automation_projects")