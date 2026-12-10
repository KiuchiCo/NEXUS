"""project retired prefixes

Revision ID: d3f8b2a61c47
Revises: c7a1d4e9f2b3
Create Date: 2026-12-02 12:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'd3f8b2a61c47'
down_revision: Union[str, Sequence[str], None] = 'c7a1d4e9f2b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if 'retired_prefixes' not in {c['name'] for c in sa.inspect(op.get_bind()).get_columns('projects')}:  # safe to run twice
        op.add_column('projects', sa.Column('retired_prefixes', postgresql.JSONB(astext_type=sa.Text()), server_default='[]', nullable=False))


def downgrade() -> None:
    op.drop_column('projects', 'retired_prefixes')
