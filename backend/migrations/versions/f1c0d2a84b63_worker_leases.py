"""Track agent worker leases, heartbeats and run timeouts.

Revision ID: f1c0d2a84b63
Revises: e73a91d2c640
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f1c0d2a84b63"
down_revision: Union[str, Sequence[str], None] = "e73a91d2c640"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("lease_owner", sa.String(80), nullable=True))
    op.add_column("agent_runs", sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agent_runs", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("agent_runs", sa.Column("timeout_seconds", sa.Integer(), nullable=False, server_default="900"))
    op.create_index("ix_agent_runs_lease_owner", "agent_runs", ["lease_owner"])
    op.create_index("ix_agent_runs_heartbeat_at", "agent_runs", ["heartbeat_at"])
    op.create_index("ix_agent_runs_lease_expires_at", "agent_runs", ["lease_expires_at"])


def downgrade() -> None:
    op.drop_index("ix_agent_runs_lease_expires_at", table_name="agent_runs")
    op.drop_index("ix_agent_runs_heartbeat_at", table_name="agent_runs")
    op.drop_index("ix_agent_runs_lease_owner", table_name="agent_runs")
    op.drop_column("agent_runs", "timeout_seconds")
    op.drop_column("agent_runs", "lease_expires_at")
    op.drop_column("agent_runs", "heartbeat_at")
    op.drop_column("agent_runs", "lease_owner")
