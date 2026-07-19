"""add seeker opportunity reports

Revision ID: 20260718_0006
Revises: 20260718_0005
"""
from alembic import op
import sqlalchemy as sa


revision = "20260718_0006"
down_revision = "20260718_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "opportunity_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("opportunity_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=120), nullable=False, server_default="other"),
        sa.Column("details", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("opportunity_id", "user_id", name="uq_opportunity_report_user"),
    )
    op.create_index("ix_opportunity_reports_opportunity_id", "opportunity_reports", ["opportunity_id"])
    op.create_index("ix_opportunity_reports_user_id", "opportunity_reports", ["user_id"])


def downgrade() -> None:
    op.drop_table("opportunity_reports")
