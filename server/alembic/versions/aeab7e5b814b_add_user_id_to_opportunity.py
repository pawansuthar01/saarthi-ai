"""add_user_id_to_opportunity

Revision ID: aeab7e5b814b
Revises: 45afe81b6aa3
Create Date: 2026-07-17 17:09:05.734906

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'aeab7e5b814b'
down_revision: Union[str, None] = '45afe81b6aa3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('opportunities', sa.Column('user_id', sa.UUID(), nullable=True))
    op.alter_column('opportunities', 'source_id',
               existing_type=sa.UUID(),
               nullable=True)
    op.create_index(op.f('ix_opportunities_user_id'), 'opportunities', ['user_id'], unique=False)
    op.create_foreign_key('fk_opportunities_user_id', 'opportunities', 'users', ['user_id'], ['id'], ondelete='CASCADE')


def downgrade() -> None:
    op.drop_constraint('fk_opportunities_user_id', 'opportunities', type_='foreignkey')
    op.drop_index(op.f('ix_opportunities_user_id'), table_name='opportunities')
    op.alter_column('opportunities', 'source_id',
               existing_type=sa.UUID(),
               nullable=False)
    op.drop_column('opportunities', 'user_id')
