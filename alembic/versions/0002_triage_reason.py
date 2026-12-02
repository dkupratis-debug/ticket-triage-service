"""Add triage reason and the manual-override flag.

Revision ID: 0002_triage_reason
Revises: 0001_create_tickets
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_triage_reason"
down_revision: str | Sequence[str] | None = "0001_create_tickets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tickets", sa.Column("triage_reason", sa.Text(), nullable=True))
    op.add_column(
        "tickets",
        sa.Column(
            "triage_overridden",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("tickets", "triage_overridden")
    op.drop_column("tickets", "triage_reason")
