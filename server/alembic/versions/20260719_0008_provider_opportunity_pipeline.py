"""provider opportunity metadata and attachment linkage

Revision ID: 20260719_0008
Revises: 20260718_0007
Create Date: 2026-07-19
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260719_0008"
down_revision = "20260718_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("opportunities", sa.Column("details_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")))
    op.add_column("opportunity_media", sa.Column("attachment_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_opportunity_media_attachment", "opportunity_media", "chat_attachments", ["attachment_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_opportunity_media_attachment_id", "opportunity_media", ["attachment_id"])


def downgrade() -> None:
    op.drop_index("ix_opportunity_media_attachment_id", table_name="opportunity_media")
    op.drop_constraint("fk_opportunity_media_attachment", "opportunity_media", type_="foreignkey")
    op.drop_column("opportunity_media", "attachment_id")
    op.drop_column("opportunities", "details_json")
