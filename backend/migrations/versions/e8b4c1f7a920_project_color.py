"""project colour

Revision ID: e8b4c1f7a920
Revises: d3f8b2a61c47
Create Date: 2026-12-02 14:00:00

Gives every existing project its own colour (in id order, from the palette) and mirrors it onto the project's graph node.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'e8b4c1f7a920'
down_revision: Union[str, Sequence[str], None] = 'd3f8b2a61c47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
PALETTE = ["#22d3ee", "#a78bfa", "#f472b6", "#fbbf24", "#34d399", "#fb7185", "#60a5fa", "#f97316", "#a3e635", "#e879f9", "#2dd4bf", "#facc15"]


def upgrade() -> None:
    conn = op.get_bind()
    if 'color' not in {c['name'] for c in sa.inspect(conn).get_columns('projects')}:  # safe to run twice
        op.add_column('projects', sa.Column('color', sa.String(length=7), nullable=True))
    taken = [r[0] for r in conn.execute(sa.text("select color from projects where color is not null"))]
    for (pid,) in conn.execute(sa.text("select id from projects where color is null order by id")).all():  # never overwrites a chosen colour
        c = min(PALETTE, key=lambda x: (taken.count(x), PALETTE.index(x)))
        taken.append(c)
        conn.execute(sa.text("update projects set color = :c where id = :i"), {"c": c, "i": pid})
        conn.execute(sa.text("update graph_nodes set props = coalesce(props, '{}'::jsonb) || jsonb_build_object('color', cast(:c as text)) "
                             "where ref_type = 'project' and ref_id = :i"), {"c": c, "i": pid})


def downgrade() -> None:
    op.execute("update graph_nodes set props = props - 'color' where ref_type = 'project'")
    op.drop_column('projects', 'color')
