"""Track estimated model spend on agent runs.

Revision ID: f17b9c2d6a40
Revises: e8b4c1f7a920
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f17b9c2d6a40"
down_revision: Union[str, Sequence[str], None] = "e8b4c1f7a920"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("agent_runs", sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("agent_runs", "cost_usd")
