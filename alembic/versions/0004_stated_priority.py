"""Store the priority a customer submits separately from the triage result.

Revision ID: 0004_stated_priority
Revises: 0003_users
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_stated_priority"
down_revision: str | Sequence[str] | None = "0003_users"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tickets",
        sa.Column("stated_priority", sa.String(length=32), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tickets", "stated_priority")
