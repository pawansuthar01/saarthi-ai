"""Add user roles.

Revision ID: 20260723_0011
Revises: 0812fde50070
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20260723_0011"
down_revision: str | None = "0812fde50070"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=24), server_default="user", nullable=False),
    )
    op.create_index("ix_users_role", "users", ["role"], unique=False)
def downgrade() -> None:
    op.drop_index("ix_users_role", table_name="users")
    op.drop_column("users", "role")
