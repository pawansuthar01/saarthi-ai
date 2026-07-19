"""add_account_type_and_provider_profile

Revision ID: 45afe81b6aa3
Revises: 20260716_0004
Create Date: 2026-07-17 17:06:03.631731

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '45afe81b6aa3'
down_revision: Union[str, None] = '20260716_0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('provider_profiles',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('organization_name', sa.String(length=180), nullable=False),
    sa.Column('organization_type', sa.String(length=120), nullable=False),
    sa.Column('website', sa.String(length=240), nullable=False),
    sa.Column('role', sa.String(length=120), nullable=False),
    sa.Column('location', sa.String(length=180), nullable=False),
    sa.Column('opportunity_types', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_provider_profiles_user_id'), 'provider_profiles', ['user_id'], unique=True)
    op.add_column('profiles', sa.Column('account_type', sa.String(length=40), nullable=False, server_default='seeker'))
    op.create_index(op.f('ix_profiles_account_type'), 'profiles', ['account_type'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_profiles_account_type'), table_name='profiles')
    op.drop_column('profiles', 'account_type')
    op.drop_index(op.f('ix_provider_profiles_user_id'), table_name='provider_profiles')
    op.drop_table('provider_profiles')
