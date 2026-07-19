"""Extended Autonomous Recruitment System

Adds extended profile fields, candidate documents, qualification sessions,
AI engagement tracking, and enhanced notification preferences.

Revision ID: 20260719_0010
Revises: 20260719_0009
Create Date: 2026-07-19
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260719_0010"
down_revision = "20260719_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ========================================================================
    # 1. Extended Profile Fields for Recruitment
    # ======================================================
    op.add_column('profiles', sa.Column('portfolio_url', sa.Text(), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('github_url', sa.Text(), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('linkedin_url', sa.Text(), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('resume_attachment_id', sa.UUID(), nullable=True))
    op.add_column('profiles', sa.Column('expected_salary', sa.String(length=120), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('notice_period', sa.String(length=80), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('availability', sa.String(length=120), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('work_authorization', sa.String(length=120), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('preferred_work_mode', sa.String(length=40), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('certifications', sa.Text(), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('projects', sa.Text(), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('languages_spoken', sa.Text(), nullable=False, server_default=''))
    op.add_column('profiles', sa.Column('years_of_experience', sa.String(length=40), nullable=False, server_default=''))

    # Foreign key for resume attachment
    op.create_foreign_key(
        'fk_profiles_resume_attachment',
        'profiles', 'chat_attachments',
        ['resume_attachment_id'], ['id'],
        ondelete='SET NULL'
    )

    # ========================================================================
    # 2. Notification Preference - Engagement Mode
    # ========================================================================
    op.add_column('notification_preferences', sa.Column('engagement_mode', sa.String(length=40), nullable=False, server_default='auto_chat'))

    # ========================================================================
    # 3. Candidate Documents Table
    # ========================================================================
    op.create_table('candidate_documents',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('document_type', sa.String(length=40), nullable=False),
        sa.Column('attachment_id', sa.UUID(), nullable=False),
        sa.Column('opportunity_id', sa.UUID(), nullable=True),
        sa.Column('verified', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('verification_status', sa.String(length=40), nullable=False, server_default='pending'),
        sa.Column('extracted_data_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('verification_notes', sa.Text(), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['attachment_id'], ['chat_attachments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='SET NULL'),
    )
    op.create_index('ix_candidate_documents_user_id', 'candidate_documents', ['user_id'], unique=False)
    op.create_index('ix_candidate_documents_attachment_id', 'candidate_documents', ['attachment_id'], unique=False)
    op.create_index('ix_candidate_documents_opportunity_id', 'candidate_documents', ['opportunity_id'], unique=False)
    op.create_index('ix_candidate_documents_user_type', 'candidate_documents', ['user_id', 'document_type'], unique=False)

    # ========================================================================
    # 4. Qualification Sessions Table
    # ========================================================================
    op.create_table('qualification_sessions',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('opportunity_id', sa.UUID(), nullable=False),
        sa.Column('chat_id', sa.UUID(), nullable=True),
        sa.Column('status', sa.String(length=40), nullable=False, server_default='started'),
        sa.Column('qualification_data_json', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='{}'),
        sa.Column('required_documents', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]'),
        sa.Column('collected_documents', postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default='[]'),
        sa.Column('conversation_summary', sa.Text(), nullable=False, server_default=''),
        sa.Column('interest_level', sa.String(length=40), nullable=False, server_default=''),
        sa.Column('declined_reason', sa.Text(), nullable=False, server_default=''),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['chat_id'], ['chats.id'], ondelete='SET NULL'),
        sa.UniqueConstraint('user_id', 'opportunity_id', name='uq_qualification_user_opp'),
    )
    op.create_index('ix_qualification_sessions_user_id', 'qualification_sessions', ['user_id'], unique=False)
    op.create_index('ix_qualification_sessions_opportunity_id', 'qualification_sessions', ['opportunity_id'], unique=False)
    op.create_index('ix_qualification_sessions_chat_id', 'qualification_sessions', ['chat_id'], unique=False)

    # ========================================================================
    # 5. AI Engagement Logs Table
    # ========================================================================
    op.create_table('ai_engagement_logs',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('opportunity_id', sa.UUID(), nullable=False),
        sa.Column('engagement_type', sa.String(length=40), nullable=False),
        sa.Column('chat_id', sa.UUID(), nullable=True),
        sa.Column('match_score', sa.Float(), nullable=False, server_default='0'),
        sa.Column('match_status', sa.String(length=40), nullable=False, server_default=''),
        sa.Column('response_status', sa.String(length=40), nullable=False, server_default='pending'),
        sa.Column('opened_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('responded_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['opportunity_id'], ['opportunities.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['chat_id'], ['chats.id'], ondelete='SET NULL'),
    )
    op.create_index('ix_ai_engagement_logs_user_id', 'ai_engagement_logs', ['user_id'], unique=False)
    op.create_index('ix_ai_engagement_logs_opportunity_id', 'ai_engagement_logs', ['opportunity_id'], unique=False)
    op.create_index('ix_ai_engagement_user_opp', 'ai_engagement_logs', ['user_id', 'opportunity_id'], unique=False)


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('ai_engagement_logs')
    op.drop_table('qualification_sessions')
    op.drop_table('candidate_documents')

    # Remove engagement_mode from notification_preferences
    op.drop_column('notification_preferences', 'engagement_mode')

    # Remove foreign key and extended profile columns
    op.drop_constraint('fk_profiles_resume_attachment', 'profiles', type_='foreignkey')
    op.drop_column('profiles', 'years_of_experience')
    op.drop_column('profiles', 'languages_spoken')
    op.drop_column('profiles', 'projects')
    op.drop_column('profiles', 'certifications')
    op.drop_column('profiles', 'preferred_work_mode')
    op.drop_column('profiles', 'work_authorization')
    op.drop_column('profiles', 'availability')
    op.drop_column('profiles', 'notice_period')
    op.drop_column('profiles', 'expected_salary')
    op.drop_column('profiles', 'resume_attachment_id')
    op.drop_column('profiles', 'linkedin_url')
    op.drop_column('profiles', 'github_url')
    op.drop_column('profiles', 'portfolio_url')
