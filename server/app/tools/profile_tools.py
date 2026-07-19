from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import Profile, User
from app.tools.base import ToolContext


PROFILE_FIELDS = {
    "first_name", "last_name", "language", "theme_preference", "desired_job", "skills",
    "education", "location", "income_range", "family_context", "about", "role",
    "department", "opportunity_focus", "avatar",
    # Extended recruitment fields
    "portfolio_url", "github_url", "linkedin_url", "expected_salary", "notice_period",
    "availability", "work_authorization", "preferred_work_mode", "certifications",
    "projects", "languages_spoken", "years_of_experience",
}


class GetUserProfileInput(BaseModel):
    pass


class GetUserProfileOutput(BaseModel):
    profile: dict[str, str]


class UpdateUserProfileInput(BaseModel):
    updates: dict[str, str] = Field(min_length=1)
    confirmed_identity_change: bool = False
    confirmed_sensitive_change: bool = False


class UpdateUserProfileOutput(BaseModel):
    updated_fields: list[str]
    profile: dict[str, str]
    pending_confirmation: dict[str, dict[str, str]] = Field(default_factory=dict)


def _as_dict(user: User, profile: Profile | None) -> dict[str, str]:
    fields = (
        {field: str(getattr(profile, field) or "") for field in PROFILE_FIELDS}
        if profile
        else {field: "" for field in PROFILE_FIELDS}
    )
    return {
        "name": user.name or "",
        **fields,
    }


def get_user_profile(db: Session, user: User, _payload: GetUserProfileInput, _context: ToolContext) -> dict:
    return {"profile": _as_dict(user, user.profile)}


def update_user_profile(db: Session, user: User, payload: UpdateUserProfileInput, _context: ToolContext) -> dict:
    invalid = set(payload.updates) - PROFILE_FIELDS
    if invalid:
        raise ValueError(f"Unsupported profile fields: {', '.join(sorted(invalid))}")

    # Theme is a UI setting.  Never let a delayed/stale AI plan replay a theme
    # value from old context after the user changed it in Settings.  The agent
    # may alter it only when the *current* user message explicitly asks for the
    # requested mode; Settings updates do not go through this tool.
    updates = dict(payload.updates)
    if "theme_preference" in updates:
        requested_theme = str(updates["theme_preference"]).strip().lower()
        current_message = str((_context.context.get("current_message") or {}).get("content") or "").lower()
        explicit_theme_request = requested_theme in current_message and any(
            phrase in current_message for phrase in ("theme", "mode", "dark", "light", "appearance")
        )
        if not explicit_theme_request:
            updates.pop("theme_preference")
    if not updates:
        profile = user.profile
        return {"updated_fields": [], "profile": _as_dict(user, profile), "pending_confirmation": {}}

    profile = user.profile
    if not profile:
        profile = Profile(user_id=user.id)
        db.add(profile)
        db.flush()
    pending_confirmation: dict[str, dict[str, str]] = {}
    sensitive_fields = {"first_name", "last_name", "education", "location"}
    account_name_parts = (user.name or "").strip().split(maxsplit=1)
    account_identity = {
        "first_name": account_name_parts[0] if account_name_parts else "",
        "last_name": account_name_parts[1] if len(account_name_parts) > 1 else "",
    }
    for field, value in updates.items():
        current_value = str(getattr(profile, field) or account_identity.get(field, "")).strip()
        next_value = value.strip()
        confirmed = payload.confirmed_identity_change if field in {"first_name", "last_name"} else payload.confirmed_sensitive_change
        if field in sensitive_fields and current_value and current_value.casefold() != next_value.casefold() and not confirmed:
            pending_confirmation[field] = {"current": current_value, "proposed": next_value}
            continue
        if field == "theme_preference" and next_value not in {"light", "dark"}:
            raise ValueError("Theme preference must be light or dark")
        setattr(profile, field, next_value)
    db.commit()
    db.refresh(profile)
    return {
        "updated_fields": sorted(set(updates) - set(pending_confirmation)),
        "profile": _as_dict(user, profile),
        "pending_confirmation": pending_confirmation,
    }
