"""Add lifecycle gates and isolated agent smoke-test runs.

Revision ID: e73a91d2c640
Revises: d91a7b3c5e20
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "e73a91d2c640"
down_revision: Union[str, Sequence[str], None] = "d91a7b3c5e20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("agents", sa.Column("reporting_format", sa.String(30), nullable=False, server_default="structured"))
    op.add_column("agents", sa.Column("lifecycle_state", sa.String(20), nullable=False, server_default="active"))
    op.add_column("agents", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("agents", sa.Column("lifecycle_approved_version", sa.Integer(), nullable=True))
    op.add_column("agent_runs", sa.Column("execution_mode", sa.String(20), nullable=False, server_default="production"))


def downgrade() -> None:
    op.drop_column("agent_runs", "execution_mode")
    op.drop_column("agents", "lifecycle_approved_version")
    op.drop_column("agents", "version")
    op.drop_column("agents", "lifecycle_state")
    op.drop_column("agents", "reporting_format")
