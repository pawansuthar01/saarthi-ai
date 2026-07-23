import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(160))
    is_onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    role: Mapped[str] = mapped_column(String(24), default="user", server_default="user", index=True)

    profile: Mapped["Profile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    provider_profile: Mapped["ProviderProfile"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    chats: Mapped[list["Chat"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class OtpChallenge(Base, TimestampMixin):
    __tablename__ = "otp_challenges"
    __table_args__ = (Index("ix_otp_challenges_phone_active", "phone", "consumed_at", "expires_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone: Mapped[str] = mapped_column(String(24), index=True)
    otp_hash: Mapped[str] = mapped_column(String(128))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Profile(Base, TimestampMixin):
    __tablename__ = "profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(80), default="")
    last_name: Mapped[str] = mapped_column(String(80), default="")
    language: Mapped[str] = mapped_column(String(80), default="English")
    theme_preference: Mapped[str] = mapped_column(String(16), default="light")
    desired_job: Mapped[str] = mapped_column(String(180), default="")
    skills: Mapped[str] = mapped_column(Text, default="")
    education: Mapped[str] = mapped_column(String(180), default="")
    location: Mapped[str] = mapped_column(String(180), default="")
    income_range: Mapped[str] = mapped_column(String(120), default="")
    family_context: Mapped[str] = mapped_column(Text, default="")
    about: Mapped[str] = mapped_column(Text, default="")
    role: Mapped[str] = mapped_column(String(180), default="")
    department: Mapped[str] = mapped_column(String(180), default="")
    opportunity_focus: Mapped[str] = mapped_column(String(180), default="")
    avatar: Mapped[str] = mapped_column(Text, default="")
    account_type: Mapped[str] = mapped_column(
        String(40),
        default="seeker",
        server_default="seeker",
        nullable=False,
        index=True,
    )

    # Extended profile fields for autonomous recruitment workflow
    portfolio_url: Mapped[str] = mapped_column(Text, default="")
    github_url: Mapped[str] = mapped_column(Text, default="")
    linkedin_url: Mapped[str] = mapped_column(Text, default="")
    resume_attachment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("chat_attachments.id", ondelete="SET NULL"), nullable=True)
    expected_salary: Mapped[str] = mapped_column(String(120), default="")
    notice_period: Mapped[str] = mapped_column(String(80), default="")
    availability: Mapped[str] = mapped_column(String(120), default="")
    work_authorization: Mapped[str] = mapped_column(String(120), default="")
    preferred_work_mode: Mapped[str] = mapped_column(String(40), default="")
    certifications: Mapped[str] = mapped_column(Text, default="")
    projects: Mapped[str] = mapped_column(Text, default="")
    languages_spoken: Mapped[str] = mapped_column(Text, default="")
    years_of_experience: Mapped[str] = mapped_column(String(40), default="")

    user: Mapped[User] = relationship(back_populates="profile")


class ProviderProfile(Base, TimestampMixin):
    __tablename__ = "provider_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    organization_name: Mapped[str] = mapped_column(String(180), default="")
    organization_type: Mapped[str] = mapped_column(String(120), default="")
    website: Mapped[str] = mapped_column(String(240), default="")
    role: Mapped[str] = mapped_column(String(120), default="")
    location: Mapped[str] = mapped_column(String(180), default="")
    opportunity_types: Mapped[list[str]] = mapped_column(JSONB, default=list)

    user: Mapped[User] = relationship(back_populates="provider_profile")


class Chat(Base, TimestampMixin):
    __tablename__ = "chats"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(240))
    summary: Mapped[str] = mapped_column(Text, default="")
    intent: Mapped[str] = mapped_column(String(160), default="")
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(back_populates="chats")
    messages: Mapped[list["Message"]] = relationship(back_populates="chat", cascade="all, delete-orphan")


class Message(Base, TimestampMixin):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(24))
    content: Mapped[str] = mapped_column(Text)
    blocks_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    model_provider: Mapped[str | None] = mapped_column(String(80))
    model_name: Mapped[str | None] = mapped_column(String(120))

    chat: Mapped[Chat] = relationship(back_populates="messages")


class ChatAttachment(Base, TimestampMixin):
    __tablename__ = "chat_attachments"
    __table_args__ = (Index("ix_chat_attachments_chat_user", "chat_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    filename: Mapped[str] = mapped_column(String(320))
    mime_type: Mapped[str] = mapped_column(String(160), default="application/octet-stream")
    kind: Mapped[str] = mapped_column(String(24), default="document")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_key: Mapped[str] = mapped_column(String(640), unique=True)
    extraction_status: Mapped[str] = mapped_column(String(24), default="uploaded")
    extraction_error: Mapped[str] = mapped_column(String(320), default="")
    extracted_text: Mapped[str] = mapped_column(Text, default="")


class ConversationState(Base, TimestampMixin):
    __tablename__ = "conversation_states"
    __table_args__ = (UniqueConstraint("chat_id", name="uq_conversation_state_chat"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    active_intent: Mapped[str] = mapped_column(String(80), default="")
    active_topic: Mapped[str] = mapped_column(String(180), default="")
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    last_results: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    selected_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    cursor: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    pending_questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class AgentRun(Base, TimestampMixin):
    __tablename__ = "agent_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(40), default="started", index=True)
    intent: Mapped[str] = mapped_column(String(80), default="")
    confidence: Mapped[float] = mapped_column(Float, default=0)
    plan_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    response_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    error: Mapped[str] = mapped_column(Text, default="")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AgentToolCall(Base, TimestampMixin):
    __tablename__ = "agent_tool_calls"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_runs.id", ondelete="CASCADE"), index=True)
    tool_call_id: Mapped[str] = mapped_column(String(120), index=True)
    tool_name: Mapped[str] = mapped_column(String(120), index=True)
    status: Mapped[str] = mapped_column(String(40), default="started")
    input_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    output_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)


class Memory(Base, TimestampMixin):
    __tablename__ = "memories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    scope: Mapped[str] = mapped_column(String(24), index=True)
    chat_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(120))
    value: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OpportunitySource(Base, TimestampMixin):
    __tablename__ = "opportunity_sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(180), unique=True)
    source_type: Mapped[str] = mapped_column(String(80), index=True)
    base_url: Mapped[str] = mapped_column(Text)
    trust_level: Mapped[int] = mapped_column(Integer, default=100)
    is_official: Mapped[bool] = mapped_column(Boolean, default=True)
    access_policy: Mapped[str] = mapped_column(String(80), default="api_or_allowed_fetch")
    last_ingested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OpportunityCategory(Base, TimestampMixin):
    __tablename__ = "opportunity_categories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(120))


class State(Base, TimestampMixin):
    __tablename__ = "states"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    code: Mapped[str | None] = mapped_column(String(16))


class Tag(Base, TimestampMixin):
    __tablename__ = "tags"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class OpportunityTag(Base):
    __tablename__ = "opportunity_tags"
    __table_args__ = (UniqueConstraint("opportunity_id", "tag_id", name="uq_opportunity_tag"),)

    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), primary_key=True)
    tag_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)


class Opportunity(Base, TimestampMixin):
    __tablename__ = "opportunities"
    __table_args__ = (
        UniqueConstraint("source_id", "source_url", name="uq_opportunity_source_url"),
        Index("ix_opportunities_category_state", "category_id", "state_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("opportunity_sources.id"), nullable=True, index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    category_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunity_categories.id"), index=True)
    state_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("states.id"), index=True)
    title: Mapped[str] = mapped_column(String(320), index=True)
    description: Mapped[str] = mapped_column(Text)
    provider_name: Mapped[str] = mapped_column(String(240), default="")
    eligibility_text: Mapped[str] = mapped_column(Text, default="")
    income_limit: Mapped[str] = mapped_column(String(120), default="")
    benefits: Mapped[str] = mapped_column(Text, default="")
    official_apply_url: Mapped[str] = mapped_column(Text, default="")
    official_website_url: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(Text)
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    location: Mapped[str] = mapped_column(String(240), default="")
    salary: Mapped[str] = mapped_column(String(160), default="")
    qualification: Mapped[str] = mapped_column(Text, default="")
    experience: Mapped[str] = mapped_column(String(160), default="")
    experience_min: Mapped[float | None] = mapped_column(Float, nullable=True)  # Minimum years of experience required
    experience_max: Mapped[float | None] = mapped_column(Float, nullable=True)  # Maximum years of experience (for role fit)
    normalized_text: Mapped[str] = mapped_column(Text, nullable=True, default="")
    work_mode: Mapped[str] = mapped_column(String(32), default="", server_default="")
    status: Mapped[str] = mapped_column(String(24), default="active", index=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    manually_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_method: Mapped[str] = mapped_column(String(48), default="official_api")
    last_verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    # Category-specific provider data (deliverables, portfolio rules, budget
    # breakdown, selection process, custom fields, etc.).  Normalised columns
    # above remain the fast/searchable common contract.
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    source: Mapped[OpportunitySource] = relationship()
    category: Mapped[OpportunityCategory] = relationship()
    state: Mapped[State | None] = relationship()


class EligibilityRule(Base, TimestampMixin):
    __tablename__ = "eligibility_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    rule_type: Mapped[str] = mapped_column(String(80))
    value: Mapped[str] = mapped_column(Text)


class RequiredDocument(Base, TimestampMixin):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str] = mapped_column(Text, default="")


class SourceSnapshot(Base, TimestampMixin):
    __tablename__ = "source_snapshots"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunity_sources.id"), index=True)
    url: Mapped[str] = mapped_column(Text)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    raw_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    content_hash: Mapped[str] = mapped_column(String(128), index=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IngestionRun(Base, TimestampMixin):
    __tablename__ = "ingestion_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_name: Mapped[str] = mapped_column(String(180), index=True)
    status: Mapped[str] = mapped_column(String(40), default="started")
    fetched_count: Mapped[int] = mapped_column(Integer, default=0)
    saved_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    error_log: Mapped[str] = mapped_column(Text, default="")


class CategoryRefresh(Base, TimestampMixin):
    """Shared lazy-refresh state; prevents repeated source work across requests."""

    __tablename__ = "category_refreshes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_allowed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(40), default="never")
    error: Mapped[str] = mapped_column(Text, default="")


class OpportunityEmbedding(Base, TimestampMixin):
    __tablename__ = "opportunity_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(JSONB)


class Organization(Base, TimestampMixin):
    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(180), unique=True, index=True)
    org_type: Mapped[str] = mapped_column(String(120), default="Company")
    website: Mapped[str] = mapped_column(String(240), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str] = mapped_column(String(180), default="")


class OpportunityRequirement(Base, TimestampMixin):
    __tablename__ = "opportunity_requirements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    requirement_type: Mapped[str] = mapped_column(String(80))  # e.g., "skill", "experience", "education"
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    value: Mapped[str] = mapped_column(Text, default="")


class OpportunitySkill(Base, TimestampMixin):
    __tablename__ = "opportunity_skills"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), index=True)
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)
    # NEW: Weighted skill matching
    importance: Mapped[str] = mapped_column(String(20), default="required")  # critical, required, preferred, bonus
    weight: Mapped[float] = mapped_column(Float, default=1.0)  # Configurable weight multiplier
    min_years_experience: Mapped[float] = mapped_column(Float, default=0.0)  # Minimum years required
    min_proficiency: Mapped[str] = mapped_column(String(20), default="")  # beginner, intermediate, advanced, expert


class OpportunityDocument(Base, TimestampMixin):
    __tablename__ = "opportunity_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(180))
    url: Mapped[str] = mapped_column(Text)
    document_type: Mapped[str] = mapped_column(String(80), default="attachment")


class OpportunityMedia(Base, TimestampMixin):
    __tablename__ = "opportunity_media"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(Text)
    media_type: Mapped[str] = mapped_column(String(80), default="image")  # e.g., "logo", "banner"
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("chat_attachments.id", ondelete="SET NULL"), nullable=True, index=True)


class OpportunityMatchingRule(Base, TimestampMixin):
    __tablename__ = "opportunity_matching_rules"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), unique=True, index=True)
    matching_mode: Mapped[str] = mapped_column(String(40), default="balanced")  # "strict", "balanced", "discovery"
    rules_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class CandidateMatch(Base, TimestampMixin):
    __tablename__ = "candidate_matches"
    __table_args__ = (Index("ix_candidate_matches_opp_user", "opportunity_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    match_score: Mapped[float] = mapped_column(Float, default=0.0)
    match_status: Mapped[str] = mapped_column(String(40), default="eligible")  # "eligible", "near_match", "not_eligible"
    match_explanation_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    opportunity: Mapped["Opportunity"] = relationship()
    user: Mapped["User"] = relationship()


class Application(Base, TimestampMixin):
    __tablename__ = "applications"
    __table_args__ = (Index("ix_applications_opp_user", "opportunity_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(40), default="applied", index=True)  # "applied", "reviewing", "shortlisted", "interview", "selected", "rejected"
    resume_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cover_letter: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Immutable submission context plus qualification answers, match explanation,
    # source document ids and consent-aware profile snapshot.
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    opportunity: Mapped["Opportunity"] = relationship()
    user: Mapped["User"] = relationship()


class ApplicationStatusHistory(Base, TimestampMixin):
    __tablename__ = "application_status_histories"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(40))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OpportunityReport(Base, TimestampMixin):
    """A seeker report is separate from application state and is auditable."""

    __tablename__ = "opportunity_reports"
    __table_args__ = (UniqueConstraint("opportunity_id", "user_id", name="uq_opportunity_report_user"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    reason: Mapped[str] = mapped_column(String(120), default="other")
    details: Mapped[str] = mapped_column(Text, default="")


class NotificationPreference(Base, TimestampMixin):
    __tablename__ = "notification_preferences"
    __table_args__ = (UniqueConstraint("user_id", "channel", name="uq_user_notification_channel"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(40))  # "in_app", "email", "whatsapp"
    # WhatsApp is opt-in.  "strong_and_eligible" is the MVP default after opt-in.
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    match_preference: Mapped[str] = mapped_column(String(40), default="strong_and_eligible")
    # AI engagement mode: "auto_chat" creates conversation automatically,
    # "notification_link" sends notification with link to start conversation
    engagement_mode: Mapped[str] = mapped_column(String(40), default="auto_chat")


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(320))
    content: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(40), default="in_app")  # "in_app", "email", "whatsapp"
    status: Mapped[str] = mapped_column(String(40), default="pending")  # "pending", "sent", "failed"
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    notification_type: Mapped[str | None] = mapped_column(String(80), nullable=True, default=None)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True, default=None)


class ContactSharingConsent(Base, TimestampMixin):
    __tablename__ = "contact_sharing_consents"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_user_opp_sharing_consent"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    share_email: Mapped[bool] = mapped_column(Boolean, default=False)
    share_phone: Mapped[bool] = mapped_column(Boolean, default=False)
    share_portfolio: Mapped[bool] = mapped_column(Boolean, default=False)
    share_github: Mapped[bool] = mapped_column(Boolean, default=False)
    share_resume: Mapped[bool] = mapped_column(Boolean, default=False)
    share_full_profile: Mapped[bool] = mapped_column(Boolean, default=False)
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    opportunity: Mapped["Opportunity"] = relationship()
    user: Mapped["User"] = relationship()


class MutualMatch(Base, TimestampMixin):
    __tablename__ = "mutual_matches"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_user_opp_mutual_match"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider_interested: Mapped[bool] = mapped_column(Boolean, default=False)
    seeker_interested: Mapped[bool] = mapped_column(Boolean, default=False)
    matched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    opportunity: Mapped["Opportunity"] = relationship()
    user: Mapped["User"] = relationship()


class NotificationDelivery(Base, TimestampMixin):
    """Channel-neutral delivery queue/audit trail.  WhatsApp is the sole active channel."""
    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint("user_id", "opportunity_id", "notification_type", name="uq_delivery_user_opp_type"),
        Index("ix_notification_deliveries_status_retry", "status", "next_retry_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(40), default="whatsapp")
    notification_type: Mapped[str] = mapped_column(String(80), default="opportunity_match")
    status: Mapped[str] = mapped_column(String(40), default="pending", index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    next_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)

    user: Mapped["User"] = relationship()
    opportunity: Mapped["Opportunity"] = relationship()



class OpportunityVerification(Base, TimestampMixin):
    __tablename__ = "opportunity_verifications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(40), default="pending_review")  # "draft", "pending_review", "verified", "rejected", "suspended"
    reviewed_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class OpportunityModeration(Base, TimestampMixin):
    __tablename__ = "opportunity_moderations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), unique=True, index=True)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    flagged_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CandidateDocument(Base, TimestampMixin):
    """Verified candidate documents for recruitment workflow (resume, certificates, portfolio, etc.)"""
    __tablename__ = "candidate_documents"
    __table_args__ = (Index("ix_candidate_documents_user_type", "user_id", "document_type"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document_type: Mapped[str] = mapped_column(String(40))  # resume, portfolio, certificate, government_id, cover_letter
    attachment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_attachments.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True, index=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_status: Mapped[str] = mapped_column(String(40), default="pending")  # pending, verified, rejected, expired
    extracted_data_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    verification_notes: Mapped[str] = mapped_column(Text, default="")

    user: Mapped["User"] = relationship()
    attachment: Mapped["ChatAttachment"] = relationship()
    opportunity: Mapped["Opportunity"] = relationship()


class QualificationSession(Base, TimestampMixin):
    """Tracks AI qualification conversation progress for a candidate-opportunity pair"""
    __tablename__ = "qualification_sessions"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_qualification_user_opp"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    chat_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("chats.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(40), default="started")  # started, collecting, documents_pending, ready_to_submit, submitted, declined
    qualification_data_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # availability, expected_salary, notice_period, etc.
    required_documents: Mapped[list[str]] = mapped_column(JSONB, default=list)  # document types still needed
    collected_documents: Mapped[list[str]] = mapped_column(JSONB, default=list)  # document IDs collected
    conversation_summary: Mapped[str] = mapped_column(Text, default="")
    interest_level: Mapped[str] = mapped_column(String(40), default="")  # high, medium, low, declined
    declined_reason: Mapped[str] = mapped_column(Text, default="")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship()
    opportunity: Mapped["Opportunity"] = relationship()
    chat: Mapped["Chat"] = relationship()


class AIEngagementLog(Base, TimestampMixin):
    """Tracks AI-initiated engagement with candidates for rate limiting and analytics"""
    __tablename__ = "ai_engagement_logs"
    __table_args__ = (Index("ix_ai_engagement_user_opp", "user_id", "opportunity_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    engagement_type: Mapped[str] = mapped_column(String(40))  # auto_chat, notification_link, whatsapp
    chat_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("chats.id", ondelete="SET NULL"), nullable=True)
    match_score: Mapped[float] = mapped_column(Float, default=0.0)
    match_status: Mapped[str] = mapped_column(String(40), default="")
    response_status: Mapped[str] = mapped_column(String(40), default="pending")  # pending, opened, interested, declined, ignored
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship()
    opportunity: Mapped["Opportunity"] = relationship()


# ══════════════════════════════════════════════════════════════════════════════
# ENHANCED AI RECRUITMENT ENGINE MODELS
# ══════════════════════════════════════════════════════════════════════

class SkillTaxonomyDB(Base, TimestampMixin):
    """Dynamic skill taxonomy stored in database for easy updates without code changes."""
    __tablename__ = "skill_taxonomy_db"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_name: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    aliases: Mapped[list[str]] = mapped_column(JSONB, default=list)
    category: Mapped[str] = mapped_column(String(80), default="general", index=True)
    technology_family: Mapped[str] = mapped_column(String(80), default="")
    parent_skill: Mapped[str] = mapped_column(String(120), default="")
    child_skills: Mapped[list[str]] = mapped_column(JSONB, default=list)
    related_skills: Mapped[list[str]] = mapped_column(JSONB, default=list)
    default_weight: Mapped[float] = mapped_column(Float, default=1.0)
    rarity_score: Mapped[float] = mapped_column(Float, default=0.5)
    is_deprecated: Mapped[bool] = mapped_column(Boolean, default=False)
    deprecation_note: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)


class SkillEvidence(Base, TimestampMixin):
    """Track evidence for each skill a candidate claims."""
    __tablename__ = "skill_evidence"
    __table_args__ = (
        Index("ix_skill_evidence_user_skill", "user_id", "skill_name"),
        UniqueConstraint("user_id", "skill_name", "evidence_source", name="uq_skill_evidence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_name: Mapped[str] = mapped_column(String(120), index=True)
    canonical_skill: Mapped[str] = mapped_column(String(120), default="")
    evidence_source: Mapped[str] = mapped_column(String(40))
    evidence_url: Mapped[str] = mapped_column(Text, default="")
    evidence_text: Mapped[str] = mapped_column(Text, default="")
    proficiency_level: Mapped[str] = mapped_column(String(20), default="unknown")
    years_experience: Mapped[float] = mapped_column(Float, default=0.0)
    last_used_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    project_count: Mapped[int] = mapped_column(Integer, default=0)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.5)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_by: Mapped[str] = mapped_column(String(40), default="")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship()


class CandidateSkillProfile(Base, TimestampMixin):
    """Aggregated skill profile for a candidate."""
    __tablename__ = "candidate_skill_profiles"
    __table_args__ = (UniqueConstraint("user_id", "skill_name", name="uq_candidate_skill"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    skill_name: Mapped[str] = mapped_column(String(120), index=True)
    canonical_skill: Mapped[str] = mapped_column(String(120), default="")
    proficiency_level: Mapped[str] = mapped_column(String(20), default="unknown")
    years_experience: Mapped[float] = mapped_column(Float, default=0.0)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.5)
    evidence_count: Mapped[int] = mapped_column(Integer, default=0)
    evidence_sources: Mapped[list[str]] = mapped_column(JSONB, default=list)
    weighted_score: Mapped[float] = mapped_column(Float, default=0.0)
    last_computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()


class OpportunityVersion(Base, TimestampMixin):
    """Track all changes to opportunities."""
    __tablename__ = "opportunity_versions"
    __table_args__ = (Index("ix_opportunity_versions_opp", "opportunity_id", "version_number"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    skills_snapshot: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    requirements_snapshot: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    changed_fields: Mapped[list[str]] = mapped_column(JSONB, default=list)
    previous_values: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    change_reason: Mapped[str] = mapped_column(Text, default="")
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    requires_rematch: Mapped[bool] = mapped_column(Boolean, default=False)
    rematch_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    rematch_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    opportunity: Mapped["Opportunity"] = relationship()


class ApplicationOutcome(Base, TimestampMixin):
    """Track final outcomes for learning feedback loop."""
    __tablename__ = "application_outcomes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), unique=True, index=True)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    outcome: Mapped[str] = mapped_column(String(40), index=True)
    outcome_stage: Mapped[str] = mapped_column(String(40), default="")
    provider_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    provider_feedback: Mapped[str] = mapped_column(Text, default="")
    rejection_reasons: Mapped[list[str]] = mapped_column(JSONB, default=list)
    candidate_feedback: Mapped[str] = mapped_column(Text, default="")
    candidate_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_score_at_apply: Mapped[float] = mapped_column(Float, default=0.0)
    was_match_accurate: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    accuracy_notes: Mapped[str] = mapped_column(Text, default="")
    outcome_recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    feedback_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    feedback_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    application: Mapped["Application"] = relationship()
    opportunity: Mapped["Opportunity"] = relationship()
    user: Mapped["User"] = relationship()


class MatchHistory(Base, TimestampMixin):
    """Store every match evaluation for analytics."""
    __tablename__ = "match_history"
    __table_args__ = (Index("ix_match_history_opp_user", "opportunity_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    opportunity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), index=True)
    opportunity_version: Mapped[int] = mapped_column(Integer, default=1)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    match_score: Mapped[float] = mapped_column(Float, default=0.0)
    match_status: Mapped[str] = mapped_column(String(40), default="")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    score_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    matched_skills: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    missing_skills: Mapped[list[dict]] = mapped_column(JSONB, default=list)
    experience_match: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    ai_summary: Mapped[str] = mapped_column(Text, default="")
    ai_recommendation: Mapped[str] = mapped_column(String(40), default="")
    actual_outcome: Mapped[str] = mapped_column(String(40), default="")
    was_accurate: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    notification_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    notification_status: Mapped[str] = mapped_column(String(40), default="")

    opportunity: Mapped["Opportunity"] = relationship()
    user: Mapped["User"] = relationship()


class NotificationLifecycle(Base, TimestampMixin):
    """Complete notification state machine."""
    __tablename__ = "notification_lifecycle"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    notification_delivery_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("notification_deliveries.id", ondelete="CASCADE"), index=True)
    state: Mapped[str] = mapped_column(String(40), index=True)
    previous_state: Mapped[str] = mapped_column(String(40), default="")
    transition_reason: Mapped[str] = mapped_column(Text, default="")
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    error_details: Mapped[str] = mapped_column(Text, default="")
    transitioned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    notification_delivery: Mapped["NotificationDelivery"] = relationship()


class CandidateReputation(Base, TimestampMixin):
    """Aggregated reputation signals for ranking."""
    __tablename__ = "candidate_reputations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    profile_completeness: Mapped[float] = mapped_column(Float, default=0.0)
    resume_quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    portfolio_quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    github_activity_score: Mapped[float] = mapped_column(Float, default=0.0)
    response_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_response_time_hours: Mapped[float] = mapped_column(Float, default=0.0)
    application_completion_rate: Mapped[float] = mapped_column(Float, default=0.0)
    withdrawal_rate: Mapped[float] = mapped_column(Float, default=0.0)
    total_applications: Mapped[int] = mapped_column(Integer, default=0)
    total_interviews: Mapped[int] = mapped_column(Integer, default=0)
    total_offers: Mapped[int] = mapped_column(Integer, default=0)
    total_hires: Mapped[int] = mapped_column(Integer, default=0)
    interview_success_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_provider_rating: Mapped[float] = mapped_column(Float, default=0.0)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)
    reputation_score: Mapped[float] = mapped_column(Float, default=50.0)
    last_computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()


class RecruitmentAnalytics(Base, TimestampMixin):
    """Daily aggregated analytics."""
    __tablename__ = "recruitment_analytics"
    __table_args__ = (
        UniqueConstraint("date", "opportunity_id", name="uq_analytics_date_opp"),
        Index("ix_recruitment_analytics_date", "date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    opportunity_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"), nullable=True, index=True)
    total_matches: Mapped[int] = mapped_column(Integer, default=0)
    strong_matches: Mapped[int] = mapped_column(Integer, default=0)
    eligible_matches: Mapped[int] = mapped_column(Integer, default=0)
    avg_match_score: Mapped[float] = mapped_column(Float, default=0.0)
    avg_confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    notifications_sent: Mapped[int] = mapped_column(Integer, default=0)
    notifications_delivered: Mapped[int] = mapped_column(Integer, default=0)
    notifications_opened: Mapped[int] = mapped_column(Integer, default=0)
    notifications_clicked: Mapped[int] = mapped_column(Integer, default=0)
    conversations_started: Mapped[int] = mapped_column(Integer, default=0)
    qualifications_completed: Mapped[int] = mapped_column(Integer, default=0)
    applications_submitted: Mapped[int] = mapped_column(Integer, default=0)
    applications_shortlisted: Mapped[int] = mapped_column(Integer, default=0)
    interviews_scheduled: Mapped[int] = mapped_column(Integer, default=0)
    offers_sent: Mapped[int] = mapped_column(Integer, default=0)
    offers_accepted: Mapped[int] = mapped_column(Integer, default=0)
    match_accuracy_rate: Mapped[float] = mapped_column(Float, default=0.0)
    avg_time_to_apply_hours: Mapped[float] = mapped_column(Float, default=0.0)
    avg_time_to_hire_days: Mapped[float] = mapped_column(Float, default=0.0)
    top_demanded_skills: Mapped[list[str]] = mapped_column(JSONB, default=list)
    skill_gap_skills: Mapped[list[str]] = mapped_column(JSONB, default=list)

    opportunity: Mapped["Opportunity"] = relationship()
