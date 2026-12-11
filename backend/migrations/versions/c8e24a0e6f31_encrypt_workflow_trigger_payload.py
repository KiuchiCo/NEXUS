"""Encrypt workflow trigger source data while retaining a redacted public snapshot.

Revision ID: c8e24a0e6f31
Revises: b7083d12ce94
"""

import sqlalchemy as sa
from alembic import op

revision = "c8e24a0e6f31"
down_revision = "b7083d12ce94"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("workflow_runs")}
    # A short-lived earlier candidate put this column in b7083d12ce94 itself.
    # Preserve any ciphertext if such an installation is already stamped there.
    if "trigger_payload_enc" not in columns:
        op.add_column("workflow_runs", sa.Column("trigger_payload_enc", sa.Text(), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("workflow_runs")}
    if "trigger_payload_enc" in columns:
        op.drop_column("workflow_runs", "trigger_payload_enc")
