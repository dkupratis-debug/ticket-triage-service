"""Create the users table.

Revision ID: 0003_users
Revises: 0002_triage_reason
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_users"
down_revision: str | Sequence[str] | None = "0002_triage_reason"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_VALUES = ("agent", "admin")


def upgrade() -> None:
    user_role = postgresql.ENUM(*_ROLE_VALUES, name="user_role", create_type=False)
    user_role.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_table("users")
    postgresql.ENUM(*_ROLE_VALUES, name="user_role").drop(
        op.get_bind(), checkfirst=True
    )
