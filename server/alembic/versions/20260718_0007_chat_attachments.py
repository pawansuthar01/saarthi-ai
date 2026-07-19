"""add multimodal chat attachments

Revision ID: 20260718_0007
Revises: 20260718_0006
"""
from alembic import op
import sqlalchemy as sa

revision = "20260718_0007"
down_revision = "20260718_0006"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "chat_attachments",
        sa.Column("id", sa.UUID(), primary_key=True, nullable=False),
        sa.Column("chat_id", sa.UUID(), sa.ForeignKey("chats.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message_id", sa.UUID(), sa.ForeignKey("messages.id", ondelete="CASCADE"), nullable=True),
        sa.Column("user_id", sa.UUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(320), nullable=False),
        sa.Column("mime_type", sa.String(160), nullable=False, server_default="application/octet-stream"),
        sa.Column("kind", sa.String(24), nullable=False, server_default="document"),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("storage_key", sa.String(640), nullable=False, unique=True),
        sa.Column("extraction_status", sa.String(24), nullable=False, server_default="uploaded"),
        sa.Column("extraction_error", sa.String(320), nullable=False, server_default=""),
        sa.Column("extracted_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    )
    op.create_index("ix_chat_attachments_chat_id", "chat_attachments", ["chat_id"])
    op.create_index("ix_chat_attachments_message_id", "chat_attachments", ["message_id"])
    op.create_index("ix_chat_attachments_user_id", "chat_attachments", ["user_id"])
    op.create_index("ix_chat_attachments_chat_user", "chat_attachments", ["chat_id", "user_id"])

def downgrade() -> None:
    op.drop_table("chat_attachments")
