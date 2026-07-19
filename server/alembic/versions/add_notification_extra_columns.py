"""
Add notification_type and metadata_json to notifications table.

Revision ID: add_notif_ext
Revises: fix_norm_text_constraint
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = 'add_notif_ext'
down_revision = 'fix_norm_text_constraint'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        'notifications',
        sa.Column('notification_type', sa.String(length=80), nullable=True)
    )
    op.add_column(
        'notifications',
        sa.Column('metadata_json', JSONB(astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column('notifications', 'metadata_json')
    op.drop_column('notifications', 'notification_type')
