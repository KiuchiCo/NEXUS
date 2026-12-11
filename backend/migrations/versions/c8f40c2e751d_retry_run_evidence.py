"""Link manual retries to their source run and preserve new evidence.

Revision ID: c8f40c2e751d
Revises: a62d41e89c70
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "c8f40c2e751d"
down_revision: Union[str, Sequence[str], None] = "a62d41e89c70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("retry_of_run_id", sa.Integer(),
                  sa.ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True))
    op.add_column("agent_runs", sa.Column("retry_evidence", sa.Text(), nullable=True))
    op.create_index("ix_agent_runs_retry_of_run_id", "agent_runs", ["retry_of_run_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_runs_retry_of_run_id", table_name="agent_runs")
    op.drop_column("agent_runs", "retry_evidence")
    op.drop_column("agent_runs", "retry_of_run_id")
