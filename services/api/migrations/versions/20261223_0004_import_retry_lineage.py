"""Import retry lineage column.

Revision ID: 20261223_0004
Revises: 20261223_0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261223_0004"
down_revision: str | None = "20261223_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "project_imports",
        sa.Column("retried_from_import_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        "fk_project_imports_retried_from",
        "project_imports",
        "project_imports",
        ["retried_from_import_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_project_imports_retried_from",
        "project_imports",
        ["retried_from_import_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_project_imports_retried_from", table_name="project_imports")
    op.drop_constraint("fk_project_imports_retried_from", "project_imports", type_="foreignkey")
    op.drop_column("project_imports", "retried_from_import_id")
