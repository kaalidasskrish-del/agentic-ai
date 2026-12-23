"""Establish an explicit empty schema baseline.

Revision ID: 20261222_0001
Revises:
Create Date: 2026-12-22
"""

revision: str = "20261222_0001"
down_revision: str | None = None
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    """No business tables are introduced by the foundation task."""


def downgrade() -> None:
    """The baseline has no schema objects to remove."""
