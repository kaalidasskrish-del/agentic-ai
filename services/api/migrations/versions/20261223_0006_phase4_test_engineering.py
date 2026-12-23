"""Phase 4 test suites, cases, datasets.

Revision ID: 20261223_0006
Revises: 20261223_0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261223_0006"
down_revision: str | None = "20261223_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "test_suites",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("project_version_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("agent_execution_id", sa.UUID(), nullable=False),
        sa.Column("stable_id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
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
        sa.UniqueConstraint("workflow_run_id", "stable_id", name="uq_test_suites_run_stable_id"),
    )
    op.create_index("ix_test_suites_version", "test_suites", ["project_version_id"])

    op.create_table(
        "test_scenarios",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("test_suite_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("stable_id", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "requirement_stable_ids",
            postgresql.JSONB(),
            server_default="[]",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["test_suite_id"], ["test_suites.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workflow_run_id", "stable_id", name="uq_test_scenarios_run_stable_id"
        ),
    )
    op.create_index("ix_test_scenarios_suite", "test_scenarios", ["test_suite_id"])

    op.create_table(
        "test_cases",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("project_version_id", sa.UUID(), nullable=False),
        sa.Column("test_suite_id", sa.UUID(), nullable=False),
        sa.Column("test_scenario_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("design_execution_id", sa.UUID(), nullable=False),
        sa.Column("stable_id", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("test_type", sa.String(length=40), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column("preconditions", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("steps", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("expected_result", sa.Text(), nullable=False),
        sa.Column("automation_suitability", sa.String(length=32), nullable=False),
        sa.Column("derivation", sa.String(length=16), nullable=False),
        sa.Column("is_inferred", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "ambiguous_requirement_flags",
            postgresql.JSONB(),
            server_default="[]",
            nullable=False,
        ),
        sa.Column(
            "review_status",
            sa.String(length=32),
            server_default="pending_review",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["design_execution_id"], ["agent_executions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_version_id"], ["project_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_scenario_id"], ["test_scenarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_suite_id"], ["test_suites.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workflow_run_id", "stable_id", name="uq_test_cases_run_stable_id"),
    )
    op.create_index("ix_test_cases_version", "test_cases", ["project_version_id"])
    op.create_index("ix_test_cases_scenario", "test_cases", ["test_scenario_id"])

    op.create_table(
        "requirement_test_mappings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("requirement_id", sa.UUID(), nullable=False),
        sa.Column("test_case_id", sa.UUID(), nullable=False),
        sa.Column("requirement_stable_id", sa.String(length=32), nullable=False),
        sa.Column("test_case_stable_id", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["requirement_id"], ["requirements.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_case_id"], ["test_cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "requirement_id", "test_case_id", name="uq_requirement_test_mappings_pair"
        ),
    )

    op.create_table(
        "test_datasets",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("workspace_id", sa.UUID(), nullable=False),
        sa.Column("project_id", sa.UUID(), nullable=False),
        sa.Column("project_version_id", sa.UUID(), nullable=False),
        sa.Column("test_case_id", sa.UUID(), nullable=False),
        sa.Column("workflow_run_id", sa.UUID(), nullable=False),
        sa.Column("data_execution_id", sa.UUID(), nullable=False),
        sa.Column("stable_id", sa.String(length=32), nullable=False),
        sa.Column("test_case_stable_id", sa.String(length=32), nullable=False),
        sa.Column(
            "requirement_stable_ids",
            postgresql.JSONB(),
            server_default="[]",
            nullable=False,
        ),
        sa.Column("dataset_kind", sa.String(length=40), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("payload", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column("deterministic_seed", sa.String(length=64), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("is_inferred", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["data_execution_id"], ["agent_executions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_version_id"], ["project_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_case_id"], ["test_cases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workflow_run_id"], ["workflow_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "workflow_run_id", "stable_id", name="uq_test_datasets_run_stable_id"
        ),
    )
    op.create_index("ix_test_datasets_case", "test_datasets", ["test_case_id"])


def downgrade() -> None:
    op.drop_index("ix_test_datasets_case", table_name="test_datasets")
    op.drop_table("test_datasets")
    op.drop_table("requirement_test_mappings")
    op.drop_index("ix_test_cases_scenario", table_name="test_cases")
    op.drop_index("ix_test_cases_version", table_name="test_cases")
    op.drop_table("test_cases")
    op.drop_index("ix_test_scenarios_suite", table_name="test_scenarios")
    op.drop_table("test_scenarios")
    op.drop_index("ix_test_suites_version", table_name="test_suites")
    op.drop_table("test_suites")