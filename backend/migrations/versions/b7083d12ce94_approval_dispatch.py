"""Bind approvals to a resolved action and persist dispatch receipts.

Revision ID: b7083d12ce94
Revises: f1c0d2a84b63
"""

import sqlalchemy as sa
from alembic import op

revision = "b7083d12ce94"
down_revision = "f1c0d2a84b63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("workflows", sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("workflow_runs", sa.Column("workflow_revision", sa.Integer(), nullable=True))
    op.add_column("approvals", sa.Column("binding_enc", sa.Text(), nullable=True))
    op.add_column("approvals", sa.Column("decided_by_user_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_approvals_decided_by_user_id", "approvals", "users",
                          ["decided_by_user_id"], ["id"], ondelete="SET NULL")
    op.add_column("approvals", sa.Column("dispatch_state", sa.String(24), nullable=True))
    op.add_column("approvals", sa.Column("dispatch_started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("approvals", sa.Column("dispatch_finished_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("approvals", "dispatch_finished_at")
    op.drop_column("approvals", "dispatch_started_at")
    op.drop_column("approvals", "dispatch_state")
    op.drop_constraint("fk_approvals_decided_by_user_id", "approvals", type_="foreignkey")
    op.drop_column("approvals", "decided_by_user_id")
    op.drop_column("approvals", "binding_enc")
    op.drop_column("workflow_runs", "workflow_revision")
    op.drop_column("workflows", "revision")
