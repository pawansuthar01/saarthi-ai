"""WhatsApp-only match delivery and consent audit fields.

Revision ID: 20260718_0005
Revises: add_notif_ext
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260718_0005"
down_revision = "add_notif_ext"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("notification_preferences", sa.Column("match_preference", sa.String(length=40), nullable=False, server_default="strong_and_eligible"))
    op.add_column("contact_sharing_consents", sa.Column("share_full_profile", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("contact_sharing_consents", sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("contact_sharing_consents", sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table(
        "notification_deliveries",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("opportunity_id", sa.UUID(), nullable=False),
        sa.Column("channel", sa.String(length=40), nullable=False, server_default="whatsapp"),
        sa.Column("notification_type", sa.String(length=80), nullable=False, server_default="opportunity_match"),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provider_message_id", sa.String(length=160), nullable=True),
        sa.Column("failure_code", sa.String(length=80), nullable=True),
        sa.Column("payload_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["opportunity_id"], ["opportunities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "opportunity_id", "notification_type", name="uq_delivery_user_opp_type"),
    )
    op.create_index("ix_notification_deliveries_user_id", "notification_deliveries", ["user_id"])
    op.create_index("ix_notification_deliveries_opportunity_id", "notification_deliveries", ["opportunity_id"])
    op.create_index("ix_notification_deliveries_status", "notification_deliveries", ["status"])
    op.create_index("ix_notification_deliveries_status_retry", "notification_deliveries", ["status", "next_retry_at"])


def downgrade() -> None:
    op.drop_index("ix_notification_deliveries_status_retry", table_name="notification_deliveries")
    op.drop_table("notification_deliveries")
    op.drop_column("contact_sharing_consents", "revoked_at")
    op.drop_column("contact_sharing_consents", "granted_at")
    op.drop_column("contact_sharing_consents", "share_full_profile")
    op.drop_column("notification_preferences", "match_preference")
