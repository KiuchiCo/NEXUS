"""per-project naming prefix

Revision ID: c7a1d4e9f2b3
Revises: bd022d75e999
Create Date: 2026-12-02 10:00:00

Backfills each project's prefix from what the old hardcoded rule used (its name; for NEXUS sub-projects its description),
so existing titles stay valid. Projects the old rule did not recognise get no prefix (set one in the project editor).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'c7a1d4e9f2b3'
down_revision: Union[str, Sequence[str], None] = 'bd022d75e999'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    if 'naming_prefix' not in {c['name'] for c in sa.inspect(conn).get_columns('projects')}:  # safe to run twice
        op.add_column('projects', sa.Column('naming_prefix', sa.String(length=60), nullable=True))
    known = {"aven": "AVEN.", "vantiq": "VANTIQ", "nexus": "NEXUS", "synth": "SYNTH", "pocketworlds": "PocketWorlds", "pocket worlds": "PocketWorlds"}
    # only projects with no policy yet: a prefix someone already set is never overwritten
    for pid, name, desc in conn.execute(sa.text("select id, name, description from projects where naming_prefix is null")).all():
        lead = (name or "").split(" | ")[0].split(" ")[0].lower().rstrip(".")
        dlead = (desc or "").strip().split(" ")[0].lower().rstrip(".,")
        prefix = known.get(lead) or (known.get(dlead) if dlead == "nexus" else None)  # unmapped projects stay without a prefix, exactly as before
        conn.execute(sa.text("update projects set naming_prefix = :p where id = :i"), {"p": prefix, "i": pid})


def downgrade() -> None:  # drops only the policy column; no record title is touched
    op.drop_column('projects', 'naming_prefix')
