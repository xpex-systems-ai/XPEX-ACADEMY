"""Separate retry count from security generation.

Revision ID: f1a2b3c4d5e6
Revises: e0f1a2b3c4d5
"""
import sqlalchemy as sa
from alembic import op

revision = "f1a2b3c4d5e6"
down_revision = "e0f1a2b3c4d5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assignmentusersubmission", sa.Column("submission_version", sa.Integer(), nullable=True))
    # Legacy first and retried submissions keep their current wire generation.
    op.execute(sa.text(
        "UPDATE assignmentusersubmission SET submission_version = COALESCE(attempt_number, 1) "
        "WHERE submission_version IS NULL"
    ))
    op.add_column("assignmentusersubmission", sa.Column(
        "returned_for_review", sa.Boolean(), nullable=False, server_default=sa.false(),
    ))


def downgrade() -> None:
    # Destructive rollback of the security token is unsafe once rework uses it.
    # Preserve columns across application rollback; a later migration may reconcile.
    raise RuntimeError("Submission generation downgrade requires explicit data reconciliation")
