import logging
import ipaddress
import re
import socket
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, select, delete

from app.db.models import User, Opportunity, OpportunityMatchingRule, OpportunityRequirement, OpportunitySkill, OpportunityMedia, ChatAttachment, CandidateMatch, Application, Notification, ContactSharingConsent, MutualMatch, OpportunityVerification, NotificationDelivery
from app.opportunities.category_registry import ensure_category, resolve_type
from app.services.matching_engine import matching_engine
from app.tools.base import ToolContext

logger = logging.getLogger(__name__)

_WORK_MODES = {"remote", "hybrid", "on-site", "onsite", "flexible"}
_DIRECT_UPDATE_FIELDS = {
    "title", "description", "location", "salary", "experience", "qualification",
    "eligibility_text", "benefits", "deadline", "official_apply_url", "official_website_url",
}


def _public_and_reachable_url(value: str) -> tuple[bool, str]:
    """Validate an official outbound URL without allowing SSRF/private hosts.

    A domain must be valid, resolve to public IP space, and return an HTTP
    response.  4xx responses still prove that the real public domain exists;
    redirects are followed only after the final destination passes the same
    safety checks.
    """
    from urllib.parse import urlparse
    value = value.strip()
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return False, "Use a complete HTTPS URL from the official public website."
    host = parsed.hostname.rstrip(".").lower()
    if len(value) > 2048 or host == "localhost" or "." not in host:
        return False, "This is not a valid public domain."
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            return False, "The URL must point to a public website."
    except (socket.gaierror, ValueError):
        return False, "That domain could not be verified."
    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: N802
            return None

    request = urllib.request.Request(value, method="HEAD", headers={"User-Agent": "Saarthi-Opportunity-Validator/1.0"})
    try:
        # Never follow a redirect before checking its destination: that would
        # let an external URL bounce validation into a private network.
        opener = urllib.request.build_opener(_NoRedirect())
        with opener.open(request, timeout=5):
            pass
    except urllib.error.HTTPError as response:
        # Public HTTP errors and redirects still prove that the official domain
        # is reachable. The browser follows the redirect for the user.
        if response.code < 300 or response.code > 499:
            return False, "That official URL could not be reached."
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False, "That official URL could not be reached."
    return True, ""


def _validate_listing_values(values: dict, *, creating: bool = False) -> str | None:
    title = values.get("title")
    if title is not None:
        clean = str(title).strip()
        if not (3 <= len(clean) <= 160) or re.fullmatch(r"https?://\S+", clean, flags=re.I):
            return "Use a clear job title between 3 and 160 characters."
    if creating:
        if not resolve_type(str(values.get("category") or "")):
            return "Choose one of Saarthi's configured opportunity types. You can also select Custom Opportunity for a new format."
    work_mode = values.get("work_mode")
    if work_mode is not None and str(work_mode).strip().lower().replace(" ", "-") not in _WORK_MODES:
        return "Work mode must be Remote, Hybrid, On-site, or Flexible."
    for key in ("description", "eligibility_text", "location", "salary", "experience", "qualification", "benefits"):
        if key in values and values[key] is not None and len(str(values[key]).strip()) > 6000:
            return f"{key.replace('_', ' ').title()} is too long."
    for key in ("official_apply_url", "official_website_url"):
        if values.get(key):
            valid, reason = _public_and_reachable_url(str(values[key]))
            if not valid:
                return reason
    return None


# ── helpers ──────────────────────────────────────────────────────────────────

def _build_normalized_text(opp: Opportunity, extra_skills: list[str] | None = None) -> str:
    """Build a searchable normalized text blob from available draft fields.
    Never raises — always returns at least an empty string."""
    parts: list[str] = []
    for field in ("title", "description", "eligibility_text", "location",
                  "experience", "salary", "qualification"):
        val = getattr(opp, field, None) or ""
        if val.strip():
            parts.append(val)
    if extra_skills:
        parts.extend(extra_skills)
    for value in (opp.details_json or {}).values():
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
        elif isinstance(value, (str, int, float)):
            parts.append(str(value))
    return " ".join(parts).lower()


def _canonical_matching_mode(value: str | None) -> str:
    """Retain the engine's modes while accepting provider-friendly labels."""
    aliases = {"skills_only": "strict", "experience_weighted": "strict", "ai_portfolio_score": "balanced", "availability": "balanced", "location": "balanced", "education": "balanced", "portfolio": "balanced", "resume": "balanced", "custom_weighting": "balanced"}
    raw = str(value or "balanced").strip().lower().replace(" ", "_")
    return aliases.get(raw, raw if raw in {"strict", "balanced", "discovery"} else "balanced")


def _creation_updates(payload) -> dict:
    data = payload.model_dump(exclude={"category", "matching_mode", "attachment_ids", "banner_attachment_id"}, exclude_none=True)
    data["matching_mode"] = payload.matching_mode
    data["attachment_ids"] = payload.attachment_ids
    if payload.banner_attachment_id:
        data["banner_attachment_id"] = payload.banner_attachment_id
    return data


def _replace_skills(db: Session, opportunity_id: uuid.UUID, required: list[str], preferred: list[str]) -> None:
    if required is None and preferred is None:
        return
    for skill in db.scalars(select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opportunity_id)).all():
        db.delete(skill)
    seen: set[tuple[str, bool]] = set()
    for names, is_required in ((required or [], True), (preferred or [], False)):
        for name in names:
            clean = str(name).strip()
            key = (clean.lower(), is_required)
            if clean and key not in seen:
                seen.add(key)
                db.add(OpportunitySkill(opportunity_id=opportunity_id, name=clean, is_required=is_required))


def _sync_attachments(db: Session, user: User, opportunity_id: uuid.UUID, attachment_ids: list[str], banner_attachment_id: str | None = None) -> None:
    """Link only attachments owned by this provider. Chat files never cross users."""
    ids = set(str(item) for item in (attachment_ids or []))
    if banner_attachment_id:
        ids.add(str(banner_attachment_id))
    for value in ids:
        try:
            attachment = db.scalar(select(ChatAttachment).where(ChatAttachment.id == uuid.UUID(value), ChatAttachment.user_id == user.id))
        except (ValueError, TypeError):
            attachment = None
        if not attachment:
            continue
        is_banner = str(attachment.id) == str(banner_attachment_id)
        media = db.scalar(select(OpportunityMedia).where(OpportunityMedia.opportunity_id == opportunity_id, OpportunityMedia.attachment_id == attachment.id))
        if not media:
            db.add(OpportunityMedia(opportunity_id=opportunity_id, attachment_id=attachment.id, url=attachment.storage_key, media_type="banner" if is_banner else ("image" if attachment.kind == "image" else "document")))
        elif is_banner:
            media.media_type = "banner"


# ── 1. create_opportunity_draft ───────────────────────────────────────────────

class CreateOpportunityDraftInput(BaseModel):
    """All fields are optional except title and category.
    A draft can be created from just a title — description and other fields
    are filled in progressively through update_opportunity_draft."""
    title: str
    category: str
    description: str = ""          # optional at draft creation
    work_mode: str | None = None
    location: str | None = None
    salary: str | None = None
    experience: str | None = None
    qualification: str | None = None
    eligibility_text: str | None = None
    matching_mode: str = "balanced"
    official_apply_url: str | None = None
    official_website_url: str | None = None
    details: dict = Field(default_factory=dict)
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    attachment_ids: list[str] = Field(default_factory=list)
    banner_attachment_id: str | None = None


def create_opportunity_draft(
    db: Session, user: User, payload: CreateOpportunityDraftInput, tool_context: ToolContext
) -> dict:
    """Create an incomplete draft.  Never fails on normalized_text."""
    try:
        validation_error = _validate_listing_values(payload.model_dump(), creating=True)
        if validation_error:
            return {"error": "invalid_listing_data", "message": validation_error}
        opportunity_type = resolve_type(payload.category)
        if not opportunity_type:
            return {"error": "invalid_listing_data", "message": "Choose a configured opportunity type or Custom Opportunity."}
        category = ensure_category(db, opportunity_type)

        # A conversation owns one working draft. Reuse it to prevent duplicate
        # records when the model retries the first action after a timeout.
        active_id = (getattr(tool_context, "context", {}) or {}).get("conversation_state", {}).get("active_opportunity", {}).get("id")
        existing = _owned_opportunity(db, user, active_id) if active_id else None
        if existing and existing.status == "draft":
            return update_opportunity_draft(db, user, UpdateOpportunityDraftInput(
                opportunity_id=str(existing.id), updates=_creation_updates(payload)
            ), tool_context) | {"created": False, "category": opportunity_type.slug}

        # ── build draft ───────────────────────────────────────────────────────
        new_opp = Opportunity(
            user_id=user.id,
            category_id=category.id,
            title=payload.title,
            description=payload.description or "",
            work_mode=payload.work_mode or "",
            location=payload.location or "",
            salary=payload.salary or "",
            experience=payload.experience or "",
            qualification=payload.qualification or "",
            eligibility_text=payload.eligibility_text or "",
            official_apply_url=payload.official_apply_url or "",
            official_website_url=payload.official_website_url or "",
            source_url=f"provider://{user.id}/{uuid.uuid4()}",
            normalized_text="",   # filled in below so it's never NULL
            status="draft",
            verified=False,
            provider_name=user.name or "Provider",
            details_json=payload.details or {},
        )
        db.add(new_opp)
        db.flush()  # get new_opp.id

        # Always generate normalized_text from available fields (never NULL)
        new_opp.normalized_text = _build_normalized_text(new_opp)

        # ── matching rule ─────────────────────────────────────────────────────
        matching_rule = OpportunityMatchingRule(
            opportunity_id=new_opp.id,
            matching_mode=_canonical_matching_mode(payload.matching_mode),
            rules_json={},
        )
        db.add(matching_rule)

        # ── verification stage ────────────────────────────────────────────────
        verification = OpportunityVerification(
            opportunity_id=new_opp.id, status="draft"
        )
        db.add(verification)

        _replace_skills(db, new_opp.id, payload.required_skills, payload.preferred_skills)
        _sync_attachments(db, user, new_opp.id, payload.attachment_ids, payload.banner_attachment_id)

        db.commit()
        logger.info("Draft created: %s (category=%s, user=%s)", new_opp.id, category.slug, user.id)
        return {
            "opportunity_id": str(new_opp.id),
            "category": category.slug,
            "status": "draft",
            "created": True,
        }

    except Exception as exc:
        db.rollback()
        logger.error("create_opportunity_draft failed: %s", exc, exc_info=True)
        return {
            "error": "draft_creation_failed",
            "message": "Could not save the draft right now due to a technical issue. Your details are still in this conversation.",
        }


# ── 2. update_opportunity_draft ───────────────────────────────────────────────

# Fields the AI might send that are NOT direct Opportunity columns
_EXTRA_UPDATE_KEYS = {"matching_mode", "required_skills", "preferred_skills", "work_mode", "attachment_ids", "banner_attachment_id", "details", "category"}
_FIELD_ALIASES = {
    "budget": "salary", "compensation": "salary", "employment_type": "employment_type",
    "openings": "openings", "application_link": "official_apply_url", "apply_url": "official_apply_url",
    "website": "official_website_url", "eligibility": "eligibility_text", "required_documents": "required_documents",
    "portfolio_requirement": "portfolio_requirement", "selection_process": "selection_process",
}


class UpdateOpportunityDraftInput(BaseModel):
    opportunity_id: str
    updates: dict  # may contain any mix of Opportunity fields + skill/mode extras


def _owned_opportunity(db: Session, user: User, opportunity_id: str) -> Opportunity | None:
    """Return an opportunity only when it belongs to the current provider."""
    try:
        return db.scalar(select(Opportunity).where(
            Opportunity.id == uuid.UUID(opportunity_id), Opportunity.user_id == user.id
        ))
    except (ValueError, TypeError, AttributeError):
        return None


def update_opportunity_draft(
    db: Session, user: User, payload: UpdateOpportunityDraftInput, tool_context: ToolContext
) -> dict:
    """Resiliently update any subset of draft fields. Recalculates normalized_text."""
    try:
        opp_id = uuid.UUID(payload.opportunity_id)
        opp = _owned_opportunity(db, user, payload.opportunity_id)
        if not opp:
            return {"error": "Opportunity not found or access denied"}
        if opp.status == "inactive":
            return {"error": "inactive_listing", "message": "This deleted opportunity is read-only."}

        updates = dict(payload.updates or {})
        updates = {_FIELD_ALIASES.get(str(key), str(key)): value for key, value in updates.items()}
        validation_error = _validate_listing_values(updates)
        if validation_error:
            return {"error": "invalid_listing_data", "message": validation_error}

        # ── apply direct column updates ───────────────────────────────────────
        details = dict(opp.details_json or {})
        for key, val in updates.items():
            if key in _EXTRA_UPDATE_KEYS:
                continue  # handled separately below
            if key in _DIRECT_UPDATE_FIELDS and val is not None:
                setattr(opp, key, val)
            elif val is not None:
                # Extensible fields are real persisted opportunity metadata, not
                # rejected placeholders. Values remain queryable in the JSONB
                # document and become part of matching/search text.
                details[key] = val
        if isinstance(updates.get("details"), dict):
            details.update(updates["details"])
        opp.details_json = details

        if updates.get("category"):
            opportunity_type = resolve_type(str(updates["category"]))
            if not opportunity_type:
                return {"error": "invalid_listing_data", "message": "Choose a configured opportunity type or Custom Opportunity."}
            opp.category_id = ensure_category(db, opportunity_type).id

        # ── work_mode (alias: work_mode is a real column now) ─────────────────
        if "work_mode" in updates and updates["work_mode"] is not None:
            opp.work_mode = str(updates["work_mode"])

        # ── matching_mode → OpportunityMatchingRule ───────────────────────────
        if "matching_mode" in updates and updates["matching_mode"]:
            matching_rule = db.scalar(
                select(OpportunityMatchingRule).where(
                    OpportunityMatchingRule.opportunity_id == opp_id
                )
            )
            if matching_rule:
                matching_rule.matching_mode = _canonical_matching_mode(updates["matching_mode"])
                matching_rule.rules_json = {**(matching_rule.rules_json or {}), "requested_mode": updates["matching_mode"]}
            else:
                db.add(OpportunityMatchingRule(
                    opportunity_id=opp_id,
                    matching_mode=_canonical_matching_mode(updates["matching_mode"]),
                    rules_json={"requested_mode": updates["matching_mode"]},
                ))

        # ── skills → OpportunitySkill ─────────────────────────────────────────
        new_required: list[str] = updates.get("required_skills") or []
        new_preferred: list[str] = updates.get("preferred_skills") or []
        if "required_skills" in updates or "preferred_skills" in updates:
            _replace_skills(db, opp_id, new_required, new_preferred)
        _sync_attachments(db, user, opp_id, updates.get("attachment_ids") or [], updates.get("banner_attachment_id"))

        # ── rebuild normalized_text from the latest state ─────────────────────
        all_skill_names = [s for s in new_required + new_preferred]
        opp.normalized_text = _build_normalized_text(opp, all_skill_names) or ""

        db.commit()
        logger.info("Draft updated: %s (fields=%s)", opp_id, list(updates.keys()))
        return {
            "opportunity_id": str(opp.id),
            "title": opp.title,
            "status": opp.status,
            "updated_fields": list(updates.keys()),
        }

    except Exception as exc:
        db.rollback()
        logger.error("update_opportunity_draft failed: %s", exc, exc_info=True)
        return {
            "error": "draft_update_failed",
            "message": "Couldn't save that update right now due to a technical issue. Your details are still available in this conversation.",
        }


# 3. analyze_opportunity_completeness
class AnalyzeOpportunityCompletenessInput(BaseModel):
    opportunity_id: str

def analyze_opportunity_completeness(db: Session, user: User, payload: AnalyzeOpportunityCompletenessInput, tool_context: ToolContext) -> dict:
    opp_id = uuid.UUID(payload.opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    category_type = resolve_type(opp.category.slug if opp.category else "")
    required = category_type.publish_required if category_type else ("title", "description")
    if str(opp.work_mode or "").lower().replace(" ", "-") in {"hybrid", "on-site", "onsite"}:
        required = (*required, "location")
    missing_fields = [field for field in required if not str(getattr(opp, field, (opp.details_json or {}).get(field, "")) or "").strip()]
    optional = ("location", "salary", "deadline", "official_apply_url", "required_skills")
    filled_optional = sum(bool(getattr(opp, field, "")) for field in optional if hasattr(opp, field))
    score = min(100, 70 + (30 if not missing_fields else 0) + min(10, filled_optional * 2))
    return {
        "opportunity_id": str(opp.id),
        "completeness_score": score,
        "missing_fields": missing_fields,
        "can_publish": not missing_fields,
        "required_fields": list(required),
    }


# 4. configure_matching_rules
class ConfigureMatchingRulesInput(BaseModel):
    opportunity_id: str
    matching_mode: str
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    required_conditions: list[dict] = []
    preferred_conditions: list[dict] = []
    weights: dict = Field(default_factory=dict)

def configure_matching_rules(db: Session, user: User, payload: ConfigureMatchingRulesInput, tool_context: ToolContext) -> dict:
    opp_id = uuid.UUID(payload.opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    # Update matching mode and preserve configurable deterministic thresholds.
    rule = db.scalar(select(OpportunityMatchingRule).where(OpportunityMatchingRule.opportunity_id == opp_id))
    if not rule:
        rule = OpportunityMatchingRule(opportunity_id=opp_id, matching_mode=_canonical_matching_mode(payload.matching_mode))
        db.add(rule)
    else:
        rule.matching_mode = _canonical_matching_mode(payload.matching_mode)
    rule.rules_json = {**(rule.rules_json or {}), "requested_mode": payload.matching_mode, "required_conditions": payload.required_conditions, "preferred_conditions": payload.preferred_conditions, "weights": payload.weights or {}}

    # Clear old rules/skills
    old_skills = db.scalars(select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opp_id)).all()
    for s in old_skills:
        db.delete(s)

    # Insert new skills
    for skill_name in payload.required_skills:
        s = OpportunitySkill(opportunity_id=opp_id, name=skill_name, is_required=True)
        db.add(s)
    for skill_name in payload.preferred_skills:
        s = OpportunitySkill(opportunity_id=opp_id, name=skill_name, is_required=False)
        db.add(s)

    old_requirements = db.scalars(select(OpportunityRequirement).where(OpportunityRequirement.opportunity_id == opp_id)).all()
    for requirement in old_requirements:
        db.delete(requirement)
    for condition, required in [(item, True) for item in payload.required_conditions] + [(item, False) for item in payload.preferred_conditions]:
        name = str(condition.get("name") or condition.get("value") or "Condition").strip()
        value = str(condition.get("value") or name).strip()
        condition_type = str(condition.get("type") or condition.get("requirement_type") or "other").strip().lower()
        if name and value:
            db.add(OpportunityRequirement(opportunity_id=opp_id, name=name, value=value, requirement_type=condition_type, is_required=required))

    db.commit()
    return {"opportunity_id": str(opp_id), "matching_mode": payload.matching_mode, "status": "configured"}


# 5. preview_opportunity
class PreviewOpportunityInput(BaseModel):
    opportunity_id: str

def preview_opportunity(db: Session, user: User, payload: PreviewOpportunityInput, tool_context: ToolContext) -> dict:
    opp_id = uuid.UUID(payload.opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    skills = db.scalars(select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opp_id)).all()
    media = db.scalars(select(OpportunityMedia).where(OpportunityMedia.opportunity_id == opp_id)).all()

    return {
        "title": opp.title,
        "description": opp.description,
        "location": opp.location,
        "salary": opp.salary,
        "experience": opp.experience,
        "qualification": opp.qualification,
        "status": opp.status,
        "skills": [{"name": s.name, "is_required": s.is_required} for s in skills],
        "details": opp.details_json or {},
        "attachments": [{"id": str(item.attachment_id) if item.attachment_id else None, "type": item.media_type} for item in media],
    }


# 6. publish_opportunity
class PublishOpportunityInput(BaseModel):
    opportunity_id: str

def publish_opportunity(db: Session, user: User, payload: PublishOpportunityInput, tool_context: ToolContext) -> dict:
    try:
        opp_id = uuid.UUID(payload.opportunity_id)
        opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
        if not opp:
            return {"error": "Opportunity not found"}
        if opp.status == "inactive":
            return {"error": "inactive_listing", "message": "This deleted opportunity cannot be published."}

        completeness = analyze_opportunity_completeness(db, user, AnalyzeOpportunityCompletenessInput(opportunity_id=str(opp_id)), tool_context)
        if not completeness.get("can_publish"):
            return {
                "error": "publish_incomplete",
                "missing_fields": completeness.get("missing_fields", []),
                "message": "The draft is saved. Add the remaining required details before publishing.",
            }

        # Rebuild normalized_text from the complete draft before publishing
        # so the search/matching index is fully up-to-date
        all_skills = db.scalars(
            select(OpportunitySkill).where(OpportunitySkill.opportunity_id == opp_id)
        ).all()
        skill_names = [s.name for s in all_skills]
        opp.normalized_text = _build_normalized_text(opp, skill_names) or ""

        opp.status = "provider_published"
        opp.verified = True
        opp.manually_verified = True
        opp.verification_method = "provider_post"

        # Update verification stage
        verification = db.scalar(select(OpportunityVerification).where(OpportunityVerification.opportunity_id == opp_id))
        if verification:
            verification.status = "verified"
        else:
            verification = OpportunityVerification(opportunity_id=opp_id, status="verified")
            db.add(verification)

        db.flush()

        # Trigger AI Candidate Matching automatically
        try:
            matches = matching_engine.match_opportunity(db, opp_id)
        except Exception as match_exc:
            logger.error("Matching engine failed after publish: %s", match_exc, exc_info=True)
            matches = []

        # Queue only opted-in Strong/Eligible seeker notifications.  Matching is
        # committed independently of delivery so WhatsApp outages never unpublish
        # an opportunity or lose CandidateMatch records.
        from app.services.notification_service import notification_service
        from app.services.ai_engagement_service import ai_engagement_service

        notification_service.queue_provider_event(
            db, user, opp, "opportunity_published", "Opportunity published", f"{opp.title} is now published and matching has started."
        )

        # Track workflow progress for enhanced provider feedback
        workflow_progress = {
            "opportunity_published": True,
            "matching_completed": True,
            "candidates_matched": len(matches),
            "notifications_queued": 0,
            "engagements_initiated": 0,
        }

        # Filter eligible matches (Strong/Eligible only)
        eligible_matches = [m for m in matches if m["match_status"] in {"Strong Match", "Eligible Match"}]

        # Trigger AI engagement for eligible matches (auto-chat or notification-link)
        if eligible_matches:
            try:
                engagement_result = ai_engagement_service.engage_all_matches(
                    db, opp, eligible_matches
                )
                workflow_progress["engagements_initiated"] = engagement_result.get("engaged_count", 0)
                logger.info(
                    "AI engagement completed: opportunity_id=%s engaged=%d skipped=%d",
                    opp_id, engagement_result.get("engaged_count", 0), engagement_result.get("skipped_count", 0)
                )
            except Exception as engage_err:
                logger.error("AI engagement failed: %s", engage_err, exc_info=True)

        # Also queue WhatsApp notifications for opted-in users
        for m in eligible_matches:
            try:
                notif_user_id = uuid.UUID(m["user_id"])
                target_user = db.scalar(select(User).where(User.id == notif_user_id))
                if not target_user:
                    continue
                delivery = notification_service.queue_opportunity_match(db, target_user, opp, m)
                if delivery:
                    workflow_progress["notifications_queued"] += 1
            except Exception as notif_err:
                # Notification queuing must never affect publishing/matching.
                logger.error("Could not queue notification for match %s: %s", m["user_id"], notif_err, exc_info=True)

        db.commit()
        logger.info(
            "Opportunity published: %s (matches=%d, notifications=%d, engagements=%d)",
            opp_id, len(matches), workflow_progress["notifications_queued"], workflow_progress["engagements_initiated"]
        )

        return {
            "opportunity_id": str(opp_id),
            "status": "published",
            "potential_matches": len(matches),
            "strong_matches": len([m for m in matches if m["match_status"] == "Strong Match"]),
            "eligible_matches": len(eligible_matches),
            "workflow_progress": workflow_progress,
        }

    except Exception as exc:
        db.rollback()
        logger.error("publish_opportunity failed: %s", exc, exc_info=True)
        return {
            "error": "publish_failed",
            "message": "Could not publish right now due to a technical issue. The draft is saved and you can try again.",
        }


# 7. list_my_opportunities
class ListMyOpportunitiesInput(BaseModel):
    limit: int = 20
    include_past: bool = False

def list_my_opportunities(db: Session, user: User, payload: ListMyOpportunitiesInput, tool_context: ToolContext) -> dict:
    statement = select(Opportunity).where(Opportunity.user_id == user.id)
    if not payload.include_past:
        statement = statement.where(Opportunity.status != "inactive")
    opps = db.scalars(statement.order_by(Opportunity.updated_at.desc()).limit(max(1, min(payload.limit, 20)))).all()

    return {
        "opportunities": [
            {
                "id": str(o.id),
                "title": o.title,
                "category": o.category.name if o.category else "Jobs",
                "status": o.status,
                "location": o.location,
                "salary": o.salary,
                "deadline": o.deadline.isoformat() if o.deadline else None
            } for o in opps
        ]
    }


# 8. close_opportunity
class CloseOpportunityInput(BaseModel):
    opportunity_id: str

def close_opportunity(db: Session, user: User, payload: CloseOpportunityInput, tool_context: ToolContext) -> dict:
    opp_id = uuid.UUID(payload.opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    opp.status = "closed"
    db.commit()
    return {"opportunity_id": str(opp_id), "title": opp.title, "status": "closed", "message": "Opportunity closed"}


# 9. Provider lifecycle controls.  These are deliberately separate from draft
# updates: status and deletion are actions with user-visible consequences.
class SetOpportunityStatusInput(BaseModel):
    opportunity_id: str
    status: str = Field(description="One of draft, provider_published, paused, closed, inactive")


_MANAGEABLE_STATUSES = {"draft", "provider_published", "paused", "closed", "inactive"}


def set_opportunity_status(
    db: Session, user: User, payload: SetOpportunityStatusInput, tool_context: ToolContext
) -> dict:
    opp = _owned_opportunity(db, user, payload.opportunity_id)
    if not opp:
        return {"error": "Opportunity not found or access denied"}
    if opp.status == "inactive":
        return {"error": "inactive_listing", "message": "This deleted opportunity is read-only."}
    status = payload.status.strip().lower().replace(" ", "_")
    if status not in _MANAGEABLE_STATUSES:
        return {"error": "Invalid status"}
    if status == "provider_published" and not (opp.title.strip() and opp.description.strip()):
        return {"error": "A title and description are required before publishing"}

    opp.status = status
    if status == "provider_published":
        opp.verified = True
        opp.manually_verified = True
        opp.verification_method = "provider_post"
    db.commit()
    return {"opportunity_id": str(opp.id), "title": opp.title, "status": status, "message": "Opportunity status updated"}


class DeleteOpportunityInput(BaseModel):
    opportunity_id: str


class DeleteAllOpportunitiesInput(BaseModel):
    confirmed: bool = False


def delete_opportunity(
    db: Session, user: User, payload: DeleteOpportunityInput, tool_context: ToolContext
) -> dict:
    """Soft-delete to the immutable past-opportunities history."""
    opp = _owned_opportunity(db, user, payload.opportunity_id)
    if not opp:
        return {"error": "Opportunity not found or access denied"}
    if opp.status == "inactive":
        return {"opportunity_id": str(opp.id), "title": opp.title, "status": "inactive", "message": "Opportunity is already deleted"}
    opp.status = "inactive"
    db.commit()
    return {"opportunity_id": str(opp.id), "title": opp.title, "status": "inactive", "message": "Opportunity moved to past opportunities"}


def delete_all_opportunities(
    db: Session, user: User, payload: DeleteAllOpportunitiesInput, tool_context: ToolContext
) -> dict:
    """Move every current provider listing into immutable Past Opportunities."""
    if not payload.confirmed:
        return {"error": "confirmation_required", "message": "Confirmation is required before deleting all current opportunities."}
    listings = db.scalars(
        select(Opportunity).where(Opportunity.user_id == user.id, Opportunity.status != "inactive")
    ).all()
    for listing in listings:
        listing.status = "inactive"
    db.commit()
    return {
        "deleted_count": len(listings),
        "status": "inactive",
        "message": "All current opportunities moved to Past Opportunities",
    }


# 9. get_applications
class GetApplicationsInput(BaseModel):
    opportunity_id: str

def get_applications(db: Session, user: User, payload: GetApplicationsInput, tool_context: ToolContext) -> dict:
    opp_id = uuid.UUID(payload.opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    apps = db.scalars(
        select(Application).where(Application.opportunity_id == opp_id)
    ).all()

    results = []
    for app in apps:
        profile = app.user.profile
        consent = db.scalar(select(ContactSharingConsent).where(ContactSharingConsent.user_id == app.user_id, ContactSharingConsent.opportunity_id == opp_id))
        
        # Share contact details only if seeker explicitly consented!
        email = app.user.phone + "@saarthi.ai" # Default fallback placeholder
        phone = app.user.phone
        
        share_email = consent.share_email if consent else False
        share_phone = consent.share_phone if consent else False

        results.append({
            "application_id": str(app.id),
            "user_id": str(app.user_id),
            "name": f"{profile.first_name} {profile.last_name}".strip() if profile else (app.user.name or "Candidate"),
            "skills": profile.skills if profile else "",
            "experience": profile.role if profile else "",
            "education": profile.education if profile else "",
            "status": app.status,
            "email": email if share_email else "Hidden (Request Consent)",
            "phone": phone if share_phone else "Hidden (Request Consent)",
            "metadata": app.metadata_json,
        })

    return {"applications": results}


# 10. search_matching_candidates
class SearchMatchingCandidatesInput(BaseModel):
    opportunity_id: str

def search_matching_candidates(db: Session, user: User, payload: SearchMatchingCandidatesInput, tool_context: ToolContext) -> dict:
    """Search candidates with privacy controls.

    Privacy model:
    - Candidates who haven't applied: Anonymized (match score + skills only)
    - Candidates who applied + gave consent: Full profile visible
    - Candidates who applied without full consent: Limited info
    """
    from app.tools.provider_candidate_search import search_matching_candidates_impl
    return search_matching_candidates_impl(db, user, payload.opportunity_id)


# 11. compare_candidates
class CompareCandidatesInput(BaseModel):
    opportunity_id: str
    user_ids: list[str]

def compare_candidates(db: Session, user: User, payload: CompareCandidatesInput, tool_context: ToolContext) -> dict:
    opp_id = uuid.UUID(payload.opportunity_id)
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
    if not opp:
        return {"error": "Opportunity not found"}

    results = []
    for uid_str in payload.user_ids:
        uid = uuid.UUID(uid_str)
        seeker = db.scalar(select(User).where(User.id == uid))
        if not seeker:
            continue
        profile = seeker.profile
        match = db.scalar(select(CandidateMatch).where(CandidateMatch.opportunity_id == opp_id, CandidateMatch.user_id == uid))
        
        results.append({
            "user_id": uid_str,
            "name": f"{profile.first_name} {profile.last_name}".strip(),
            "skills": profile.skills,
            "experience": profile.role,
            "education": profile.education,
            "match_score": match.match_score if match else 0.0,
            "match_explanation": match.match_explanation_json if match else {}
        })

    return {"comparison": results}


# 12. shortlist_candidate
class ShortlistCandidateInput(BaseModel):
    application_id: str = Field(default="", description="Application ID (if candidate has applied)")
    candidate_id: str = Field(default="", description="Anonymized Candidate ID (e.g., #f4a2) if candidate has not applied yet")
    opportunity_id: str = Field(default="", description="Opportunity ID (required if using candidate_id)")

def shortlist_candidate(db: Session, user: User, payload: ShortlistCandidateInput, tool_context: ToolContext) -> dict:
    app = None
    
    # 1. Resolve application by application_id
    if payload.application_id:
        app_id = uuid.UUID(payload.application_id)
        app = db.scalar(select(Application).join(Opportunity).where(Application.id == app_id, Opportunity.user_id == user.id))
        if not app:
            return {"error": "Application not found"}

    # 2. Resolve by candidate_id and opportunity_id
    elif payload.candidate_id and payload.opportunity_id:
        opp_id = uuid.UUID(payload.opportunity_id)
        opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
        if not opp:
            return {"error": "Opportunity not found or access denied"}
        
        # Clean candidate_id (remove '#' prefix if present)
        prefix = payload.candidate_id.lstrip("#")
        if len(prefix) < 4:
            return {"error": "candidate_id must be at least 4 hex characters"}
        
        # Find matching CandidateMatch for this opportunity where user_id starts with this prefix
        matches = db.scalars(
            select(CandidateMatch).where(CandidateMatch.opportunity_id == opp_id)
        ).all()
        
        matched_user_id = None
        for m in matches:
            if str(m.user_id).startswith(prefix):
                matched_user_id = m.user_id
                break
                
        if not matched_user_id:
            # Also try on-the-fly matches
            engine_matches = matching_engine.match_opportunity(db, opp_id)
            for m in engine_matches:
                if str(m["user_id"]).startswith(prefix):
                    matched_user_id = m["user_id"]
                    break
        
        if not matched_user_id:
            return {"error": f"No candidate matching ID {payload.candidate_id} found for this opportunity"}
            
        # Check if an application already exists
        app = db.scalar(select(Application).where(Application.opportunity_id == opp_id, Application.user_id == matched_user_id))
        if not app:
            # Create a new Application with status "shortlisted"
            app = Application(
                id=uuid.uuid4(),
                opportunity_id=opp_id,
                user_id=matched_user_id,
                status="shortlisted",
                metadata_json={
                    "shortlisted_by_provider": True,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
            )
            db.add(app)
            db.flush()

    if not app:
        return {"error": "Please provide either application_id or both candidate_id and opportunity_id."}

    app.status = "shortlisted"
    db.add(Notification(
        user_id=app.user_id,
        title="You were shortlisted",
        content=f"You were shortlisted for {app.opportunity.title}.",
        channel="in_app",
        status="sent",
        notification_type="candidate_shortlisted",
        metadata_json={"opportunity_id": str(app.opportunity_id), "application_id": str(app.id)}
    ))
    db.commit()
    return {"application_id": str(app.id), "status": "shortlisted", "message": "Candidate shortlisted successfully"}


# 13. update_application_status
class UpdateApplicationStatusInput(BaseModel):
    application_id: str
    status: str

def update_application_status(db: Session, user: User, payload: UpdateApplicationStatusInput, tool_context: ToolContext) -> dict:
    app_id = uuid.UUID(payload.application_id)
    app = db.scalar(select(Application).join(Opportunity).where(Application.id == app_id, Opportunity.user_id == user.id))
    if not app:
        return {"error": "Application not found"}

    allowed = {"submitted", "shortlisted", "rejected", "interview_scheduled", "offer_sent", "closed"}
    if payload.status not in allowed:
        return {"error": "Invalid application status"}
    app.status = payload.status
    labels = {"shortlisted": "You were shortlisted", "rejected": "Application update", "interview_scheduled": "Interview scheduled", "offer_sent": "Offer sent", "closed": "Application closed"}
    if payload.status in labels:
        db.add(Notification(user_id=app.user_id, title=labels[payload.status], content=f"Your application for {app.opportunity.title} is now {payload.status.replace('_', ' ')}.", channel="in_app", status="sent", notification_type=f"application_{payload.status}", metadata_json={"opportunity_id": str(app.opportunity_id), "application_id": str(app.id)}))
    db.commit()
    return {"application_id": str(app_id), "status": payload.status, "message": "Status updated successfully"}


# 14. send_candidate_notification
class SendCandidateNotificationInput(BaseModel):
    user_id: str = Field(default="", description="Candidate's user ID (UUID) - primary identifier")
    phone: str = Field(default="", description="Candidate's phone number (unique) - preferred lookup method")
    candidate_id: str = Field(default="", description="Anonymized Candidate ID (e.g., #15a6)")
    opportunity_id: str = Field(default="", description="Opportunity ID for context")
    title: str
    content: str
    notification_type: str = Field(default="general", description="Type: general, interview_scheduled, offer_sent, etc.")


def _normalize_phone(phone: str) -> str:
    """Normalize phone number for consistent lookup."""
    if not phone:
        return ""
    # Remove spaces, dashes, parentheses
    clean = "".join(c for c in phone if c.isdigit() or c == "+")
    # Add country code if missing (assume India +91)
    if clean and not clean.startswith("+"):
        if clean.startswith("91") and len(clean) >= 12:
            clean = "+" + clean
        elif len(clean) == 10:
            clean = "+91" + clean
    return clean


def _resolve_candidate_id(db: Session, user_id: str, phone: str, opportunity_id: str, candidate_id: str = "") -> tuple[uuid.UUID | None, str]:
    """Resolve candidate identifier from user_id, phone number, or anonymized candidate_id.

    Returns (user_id, error_message). Phone is the preferred unique identifier.
    """
    # 1. Try direct UUID first
    if user_id:
        try:
            uid = uuid.UUID(user_id)
            candidate = db.scalar(select(User).where(User.id == uid))
            if candidate:
                return uid, ""
        except (ValueError, TypeError):
            pass

    # 2. Try phone number lookup (PREFERRED - phone is unique)
    if phone:
        normalized = _normalize_phone(phone)
        if normalized:
            # Try exact match first
            candidate = db.scalar(select(User).where(User.phone == normalized))
            if candidate:
                return candidate.id, ""

            # Try without country code
            if normalized.startswith("+91"):
                candidate = db.scalar(select(User).where(User.phone == normalized[3:]))
                if candidate:
                    return candidate.id, ""

            # Try with different formats
            digits_only = "".join(c for c in normalized if c.isdigit())
            if len(digits_only) >= 10:
                last_10 = digits_only[-10:]
                candidate = db.scalar(
                    select(User).where(
                        User.phone.endswith(last_10)
                    )
                )
                if candidate:
                    return candidate.id, ""

        return None, f"No user found with phone number: {phone}"

    # 2.5. Try anonymized candidate_id lookup
    if candidate_id and opportunity_id:
        try:
            opp_id = uuid.UUID(opportunity_id)
            prefix = candidate_id.lstrip("#")
            if len(prefix) >= 4:
                # Find matching CandidateMatch for this opportunity where user_id starts with this prefix
                matches = db.scalars(
                    select(CandidateMatch).where(CandidateMatch.opportunity_id == opp_id)
                ).all()
                for m in matches:
                    if str(m.user_id).startswith(prefix):
                        return m.user_id, ""
                        
                # Also try on-the-fly matching
                engine_matches = matching_engine.match_opportunity(db, opp_id)
                for m in engine_matches:
                    if str(m["user_id"]).startswith(prefix):
                        return uuid.UUID(m["user_id"]), ""
        except Exception as exc:
            logger.error("Failed to resolve candidate_id: %s", exc)

    # 3. If opportunity_id provided, suggest using candidate list
    if opportunity_id:
        return None, "Please provide the candidate's phone number, user_id, or candidate_id. Use search_matching_candidates to get candidate details."

    return None, "Please provide either user_id, phone number, or candidate_id to identify the candidate."


def send_candidate_notification(db: Session, user: User, payload: SendCandidateNotificationInput, tool_context: ToolContext) -> dict:
    """Send notification to a candidate with robust identifier resolution."""
    try:
        # Resolve candidate ID using phone, user_id, or candidate_id
        uid, error_msg = _resolve_candidate_id(
            db,
            payload.user_id,
            payload.phone,
            payload.opportunity_id,
            payload.candidate_id
        )

        if not uid:
            return {
                "error": "candidate_not_found",
                "message": error_msg,
                "provided_user_id": payload.user_id,
                "provided_phone": payload.phone,
            }

        # Get candidate details
        candidate = db.scalar(select(User).where(User.id == uid))
        if not candidate:
            return {
                "error": "candidate_not_found",
                "message": "The candidate user ID is invalid or the user no longer exists.",
            }

        # Create notification
        notif = Notification(
            user_id=uid,
            title=payload.title,
            content=payload.content,
            channel="in_app",
            status="sent",
            notification_type=payload.notification_type,
            metadata_json={
                "opportunity_id": payload.opportunity_id,
                "sender_id": str(user.id),
                "sender_name": user.name or "Provider",
            }
        )
        db.add(notif)

        # Also queue WhatsApp notification if enabled
        from app.db.models import NotificationPreference, NotificationDelivery

        whatsapp_pref = db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == uid,
                NotificationPreference.channel == "whatsapp",
                NotificationPreference.enabled.is_(True)
            )
        )
        whatsapp_queued = False
        if whatsapp_pref and candidate.phone:
            opp_id = None
            if payload.opportunity_id:
                try:
                    opp_id = uuid.UUID(payload.opportunity_id)
                except (ValueError, TypeError):
                    pass

            if opp_id:
                db.execute(
                    delete(NotificationDelivery).where(
                        NotificationDelivery.user_id == uid,
                        NotificationDelivery.opportunity_id == opp_id,
                        NotificationDelivery.notification_type == payload.notification_type
                    )
                )

            delivery = NotificationDelivery(
                user_id=uid,
                opportunity_id=opp_id,
                channel="whatsapp",
                notification_type=payload.notification_type,
                status="pending",
                payload_json={"message": f"{payload.title}\n\n{payload.content}"}
            )
            db.add(delivery)
            whatsapp_queued = True

        db.commit()

        # Try to deliver immediately in dev/realtime mode
        if whatsapp_queued:
            try:
                from app.services.notification_service import notification_service
                notification_service.deliver_pending(db)
            except Exception as e:
                logger.error("Immediate WhatsApp delivery failed: %s", e)

        logger.info(
            "Notification sent: type=%s user_id=%s phone=%s sender=%s whatsapp_queued=%s",
            payload.notification_type, uid, candidate.phone, user.id, whatsapp_queued
        )

        return {
            "status": "sent",
            "notification_id": str(notif.id),
            "recipient_id": str(uid),
            "recipient_phone": candidate.phone,
            "whatsapp_queued": whatsapp_queued,
            "message": "Notification sent successfully"
        }

    except Exception as exc:
        db.rollback()
        logger.error("send_candidate_notification failed: %s", exc, exc_info=True)
        return {
            "error": "notification_failed",
            "message": f"Could not send notification due to a technical issue: {str(exc)[:100]}",
        }


# 15. schedule_interview - Dedicated interview scheduling tool
class ScheduleInterviewInput(BaseModel):
    opportunity_id: str
    user_id: str = Field(default="", description="Candidate's user ID (UUID)")
    phone: str = Field(default="", description="Candidate's phone number (unique) - preferred")
    candidate_id: str = Field(default="", description="Anonymized Candidate ID (e.g., #15a6)")
    interview_date: str = Field(description="Interview date/time (e.g., 'Tomorrow at 5:00 PM')")
    interview_format: str = Field(default="video_call", description="video_call, phone, in_person")
    meeting_link: str = Field(default="", description="Video call link if applicable")
    location: str = Field(default="", description="Physical location if in-person")
    notes: str = Field(default="", description="Additional instructions for candidate")


def schedule_interview(db: Session, user: User, payload: ScheduleInterviewInput, tool_context: ToolContext) -> dict:
    """Schedule an interview with a candidate. Uses phone number (unique), user_id, or candidate_id."""
    try:
        # Verify opportunity ownership
        opp_id = uuid.UUID(payload.opportunity_id)
        opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id, Opportunity.user_id == user.id))
        if not opp:
            return {"error": "opportunity_not_found", "message": "Opportunity not found or access denied"}

        # Resolve candidate using phone, user_id, or candidate_id
        uid, error_msg = _resolve_candidate_id(
            db,
            payload.user_id,
            payload.phone,
            payload.opportunity_id,
            payload.candidate_id
        )

        if not uid:
            return {
                "error": "candidate_not_found",
                "message": error_msg,
                "provided_user_id": payload.user_id,
                "provided_phone": payload.phone,
                "suggestion": "Use search_matching_candidates to get candidate phone numbers.",
            }

        candidate = db.scalar(select(User).where(User.id == uid))
        if not candidate:
            return {"error": "candidate_not_found", "message": "Candidate user not found"}

        candidate_name = "Candidate"
        if candidate.profile:
            candidate_name = f"{candidate.profile.first_name} {candidate.profile.last_name}".strip() or candidate.name or "Candidate"

        # Update application status if exists
        app = db.scalar(
            select(Application).where(
                Application.opportunity_id == opp_id,
                Application.user_id == uid
            )
        )
        if app:
            app.status = "interview_scheduled"
            if not app.metadata_json:
                app.metadata_json = {}
            app.metadata_json["interview"] = {
                "date": payload.interview_date,
                "format": payload.interview_format,
                "meeting_link": payload.meeting_link,
                "location": payload.location,
                "notes": payload.notes,
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
                "scheduled_by": str(user.id),
            }

        # Build notification content
        content_parts = [
            f"Interview scheduled for {opp.title}",
            f"Date & Time: {payload.interview_date}",
            f"Format: {payload.interview_format.replace('_', ' ').title()}",
        ]
        if payload.meeting_link:
            content_parts.append(f"Meeting Link: {payload.meeting_link}")
        if payload.location:
            content_parts.append(f"Location: {payload.location}")
        if payload.notes:
            content_parts.append(f"Notes: {payload.notes}")

        content = "\n".join(content_parts)

        # Create in-app notification
        notif = Notification(
            user_id=uid,
            title=f"Interview Scheduled: {opp.title}",
            content=content,
            channel="in_app",
            status="sent",
            notification_type="interview_scheduled",
            metadata_json={
                "opportunity_id": str(opp_id),
                "opportunity_title": opp.title,
                "interview_date": payload.interview_date,
                "interview_format": payload.interview_format,
                "meeting_link": payload.meeting_link,
                "location": payload.location,
                "provider_id": str(user.id),
                "provider_name": user.name or opp.provider_name,
            }
        )
        db.add(notif)

        # Also queue WhatsApp notification if enabled
        from app.db.models import NotificationPreference, NotificationDelivery

        whatsapp_pref = db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == uid,
                NotificationPreference.channel == "whatsapp",
                NotificationPreference.enabled.is_(True)
            )
        )
        whatsapp_queued = False
        if whatsapp_pref and candidate.phone:
            whatsapp_message = f"""Interview Scheduled!

{opp.title}
Date: {payload.interview_date}
Format: {payload.interview_format.replace('_', ' ').title()}
"""
            if payload.meeting_link:
                whatsapp_message += f"\nJoin: {payload.meeting_link}"
            if payload.notes:
                whatsapp_message += f"\n\n{payload.notes}"

            db.execute(
                delete(NotificationDelivery).where(
                    NotificationDelivery.user_id == uid,
                    NotificationDelivery.opportunity_id == opp_id,
                    NotificationDelivery.notification_type == "interview_scheduled"
                )
            )

            delivery = NotificationDelivery(
                user_id=uid,
                opportunity_id=opp_id,
                channel="whatsapp",
                notification_type="interview_scheduled",
                status="pending",
                payload_json={"message": whatsapp_message}
            )
            db.add(delivery)
            whatsapp_queued = True

        db.commit()

        # Try to deliver immediately in dev/realtime mode
        if whatsapp_queued:
            try:
                from app.services.notification_service import notification_service
                notification_service.deliver_pending(db)
            except Exception as e:
                logger.error("Immediate WhatsApp delivery failed in schedule_interview: %s", e)

        logger.info(
            "Interview scheduled: opportunity=%s candidate=%s date=%s",
            opp_id, uid, payload.interview_date
        )

        return {
            "status": "scheduled",
            "opportunity_id": str(opp_id),
            "candidate_id": str(uid),
            "candidate_name": candidate_name,
            "interview_date": payload.interview_date,
            "interview_format": payload.interview_format,
            "notification_sent": True,
            "whatsapp_queued": whatsapp_queued,
            "message": f"Interview scheduled with {candidate_name} for {payload.interview_date}",
        }

    except Exception as exc:
        db.rollback()
        logger.error("schedule_interview failed: %s", exc, exc_info=True)
        return {
            "error": "scheduling_failed",
            "message": f"Could not schedule interview: {str(exc)[:100]}",
        }
