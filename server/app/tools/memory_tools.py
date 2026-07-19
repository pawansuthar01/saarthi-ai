from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Memory, User
from app.tools.base import ToolContext


# Recruitment-specific memory keys that are durable across conversations
# These should be checked before asking qualification questions
RECRUITMENT_MEMORY_KEYS = {
    "expected_salary",      # Candidate's salary expectations
    "notice_period",        # Current notice period
    "availability",         # When can they start
    "preferred_work_mode",  # Remote/hybrid/onsite preference
    "interview_availability",  # Best times for interviews
    "relocation_willingness",  # Willing to relocate
    "visa_status",          # Work authorization status
    "current_employer",     # Current company (for confidentiality)
    "job_search_status",    # Active/passive/not looking
}

# Keys that should be protected from casual overwrites
SENSITIVE_MEMORY_KEYS = {
    "experience",
    "expected_salary",
    "current_employer",
}


class SaveMemoryInput(BaseModel):
    scope: str = "profile"
    key: str
    value: str
    confidence: float = Field(default=0.6, ge=0, le=1)
    confirmed_sensitive_change: bool = False


class SaveMemoryOutput(BaseModel):
    saved: bool
    pending_confirmation: dict[str, str] = Field(default_factory=dict)


class GetMemoryInput(BaseModel):
    scope: str | None = None
    limit: int = Field(default=20, ge=1, le=50)
    keys: list[str] | None = Field(default=None, description="Filter by specific keys")


class GetMemoryOutput(BaseModel):
    memories: list[dict]


class GetRecruitmentContextInput(BaseModel):
    """Get all recruitment-relevant memory for qualification conversations."""
    pass


def save_memory(db: Session, user: User, payload: SaveMemoryInput, tool_context: ToolContext) -> dict:
    existing = db.scalar(select(Memory).where(Memory.user_id == user.id, Memory.scope == payload.scope, Memory.key == payload.key))

    # Protect sensitive keys from casual overwrites
    if (
        existing
        and payload.key.casefold() in {k.casefold() for k in SENSITIVE_MEMORY_KEYS}
        and existing.value.casefold() != payload.value.casefold()
        and not payload.confirmed_sensitive_change
    ):
        return {"saved": False, "pending_confirmation": {"current": existing.value, "proposed": payload.value}}

    if existing:
        if payload.confidence >= existing.confidence:
            existing.value = payload.value
            existing.confidence = payload.confidence
    else:
        db.add(Memory(user_id=user.id, scope=payload.scope, key=payload.key, value=payload.value, confidence=payload.confidence))
    db.commit()
    return {"saved": True, "pending_confirmation": {}}


def get_memory(db: Session, user: User, payload: GetMemoryInput, _tool_context: ToolContext) -> dict:
    stmt = select(Memory).where(Memory.user_id == user.id)
    if payload.scope:
        stmt = stmt.where(Memory.scope == payload.scope)
    if payload.keys:
        stmt = stmt.where(Memory.key.in_(payload.keys))
    rows = db.scalars(stmt.order_by(Memory.updated_at.desc()).limit(payload.limit)).all()
    return {
        "memories": [
            {"scope": row.scope, "key": row.key, "value": row.value, "confidence": row.confidence}
            for row in rows
        ]
    }


def get_recruitment_context(db: Session, user: User, _payload: GetRecruitmentContextInput, _tool_context: ToolContext) -> dict:
    """Get all recruitment-relevant data to avoid repeated qualification questions.

    Returns profile fields and memory keys relevant to job applications.
    """
    profile = user.profile
    context = {}

    # Get profile-based recruitment data
    if profile:
        context["profile"] = {
            "expected_salary": profile.expected_salary or "",
            "notice_period": profile.notice_period or "",
            "availability": profile.availability or "",
            "preferred_work_mode": profile.preferred_work_mode or "",
            "work_authorization": profile.work_authorization or "",
            "location": profile.location or "",
            "years_of_experience": profile.years_of_experience or "",
        }

    # Get memory-based recruitment data
    memories = db.scalars(
        select(Memory).where(
            Memory.user_id == user.id,
            Memory.scope == "global",
            Memory.key.in_(RECRUITMENT_MEMORY_KEYS),
        )
    ).all()

    context["memories"] = {
        mem.key: {"value": mem.value, "confidence": mem.confidence}
        for mem in memories
    }

    # Determine what's already known (no need to ask again)
    context["known_fields"] = []
    context["unknown_fields"] = []

    for field in ["expected_salary", "notice_period", "availability", "preferred_work_mode"]:
        profile_val = context.get("profile", {}).get(field, "")
        memory_val = context.get("memories", {}).get(field, {}).get("value", "")

        if profile_val or memory_val:
            context["known_fields"].append(field)
        else:
            context["unknown_fields"].append(field)

    return context
