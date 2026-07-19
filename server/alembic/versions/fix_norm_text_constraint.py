"""
Migration: Make normalized_text nullable and add server_default empty string.

This allows opportunity drafts to be created and progressively updated
without immediately having all searchable text content.

Revision: fix_norm_text_constraint
"""
from alembic import op
import sqlalchemy as sa

revision = 'fix_norm_text_constraint'
down_revision = 'ab5170fcc4a0'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Set a server default so existing NULL rows (if any) are safe
    op.alter_column(
        'opportunities',
        'normalized_text',
        existing_type=sa.Text(),
        nullable=True,
        server_default='',
    )

    # 2. Backfill any accidental NULLs with empty string
    op.execute("UPDATE opportunities SET normalized_text = '' WHERE normalized_text IS NULL")

    # 3. Add work_mode column for provider-created drafts
    op.add_column(
        'opportunities',
        sa.Column('work_mode', sa.String(length=32), nullable=False, server_default='')
    )


def downgrade() -> None:
    # Make it NOT NULL again (only safe if all rows are non-null)
    op.execute("UPDATE opportunities SET normalized_text = '' WHERE normalized_text IS NULL")
    op.alter_column(
        'opportunities',
        'normalized_text',
        existing_type=sa.Text(),
        nullable=False,
        server_default=None,
    )
    op.drop_column('opportunities', 'work_mode')
