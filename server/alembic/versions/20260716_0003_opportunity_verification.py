"""Add verification provenance for API and manually reviewed seed records."""

from alembic import op
import sqlalchemy as sa


revision = "20260716_0003"
down_revision = "20260716_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("opportunities", sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("opportunities", sa.Column("manually_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("opportunities", sa.Column("verification_method", sa.String(length=48), nullable=False, server_default="official_api"))
    op.create_index("ix_opportunities_verified", "opportunities", ["verified"])


def downgrade() -> None:
    op.drop_index("ix_opportunities_verified", table_name="opportunities")
    op.drop_column("opportunities", "verification_method")
    op.drop_column("opportunities", "manually_verified")
    op.drop_column("opportunities", "verified")
