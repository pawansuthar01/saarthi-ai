"""Add shared lazy category refresh state."""

from alembic import op
import sqlalchemy as sa


revision = "20260716_0004"
down_revision = "20260716_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "category_refreshes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_allowed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="never"),
        sa.Column("error", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("category"),
    )
    op.create_index("ix_category_refreshes_category", "category_refreshes", ["category"])
    op.create_index("ix_category_refreshes_next_allowed_at", "category_refreshes", ["next_allowed_at"])


def downgrade() -> None:
    op.drop_index("ix_category_refreshes_next_allowed_at", table_name="category_refreshes")
    op.drop_index("ix_category_refreshes_category", table_name="category_refreshes")
    op.drop_table("category_refreshes")
