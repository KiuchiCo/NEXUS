"""Persist each model call and keep execution separate from verification.

Revision ID: a62d41e89c70
Revises: f17b9c2d6a40
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "a62d41e89c70"
down_revision: Union[str, Sequence[str], None] = "f17b9c2d6a40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "model_attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_id", sa.Integer(), sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("call_index", sa.Integer(), nullable=False),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("providers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("provider_name", sa.String(100), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("lane", sa.String(20), nullable=True),
        sa.Column("route_reason", sa.Text(), nullable=True),
        sa.Column("config_fingerprint", sa.String(64), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="started"),
        sa.Column("failure_category", sa.String(40), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("verification_status", sa.String(30), nullable=False, server_default="unverified"),
        sa.Column("verification_evidence", sa.Text(), nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tokens_out", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estimated_cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("run_id", "call_index", name="uq_model_attempt_run_call"),
    )
    op.create_index("ix_model_attempts_run_id", "model_attempts", ["run_id"])
    op.create_index("ix_model_attempts_status", "model_attempts", ["status"])
    op.create_index("ix_model_attempts_verification_status", "model_attempts", ["verification_status"])


def downgrade() -> None:
    op.drop_index("ix_model_attempts_verification_status", table_name="model_attempts")
    op.drop_index("ix_model_attempts_status", table_name="model_attempts")
    op.drop_index("ix_model_attempts_run_id", table_name="model_attempts")
    op.drop_table("model_attempts")
