"""Record evidence-backed task verification.

Revision ID: d91a7b3c5e20
Revises: c8f40c2e751d
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d91a7b3c5e20"
down_revision: Union[str, Sequence[str], None] = "c8f40c2e751d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "task_verifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verifier_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("evidence", sa.Text(), nullable=False),
        sa.Column("criteria_snapshot", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_task_verifications_task_id", "task_verifications", ["task_id"])
    op.create_index("ix_task_verifications_run_id", "task_verifications", ["run_id"])
    op.create_index("ix_task_verifications_verifier_user_id", "task_verifications", ["verifier_user_id"])
    op.create_index("ix_task_verifications_outcome", "task_verifications", ["outcome"])
    op.create_index("ix_task_verifications_created_at", "task_verifications", ["created_at"])
    # Preserve historical task states without implying that they were verified.
    op.execute("""
        INSERT INTO task_verifications (task_id, outcome, evidence, criteria_snapshot, created_at)
        SELECT id, 'unverified',
               'Task was marked done before evidence-backed verification was introduced; no verification evidence was available during migration.',
               coalesce(criteria, ''), now()
        FROM tasks WHERE status = 'done'
    """)


def downgrade() -> None:
    op.drop_index("ix_task_verifications_created_at", table_name="task_verifications")
    op.drop_index("ix_task_verifications_outcome", table_name="task_verifications")
    op.drop_index("ix_task_verifications_verifier_user_id", table_name="task_verifications")
    op.drop_index("ix_task_verifications_run_id", table_name="task_verifications")
    op.drop_index("ix_task_verifications_task_id", table_name="task_verifications")
    op.drop_table("task_verifications")
