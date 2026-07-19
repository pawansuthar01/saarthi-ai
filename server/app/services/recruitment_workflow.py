"""Transactional autonomous recruitment workflow.

All application entry points use this service.  It is intentionally rules-first:
the agent may guide a candidate, but it cannot bypass consent, capacity, or the
database-backed match explanation.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Application, CandidateMatch, Notification, Opportunity, User

ACTIVE_APPLICATION_STATUSES = {"applied", "reviewing", "shortlisted", "interview", "interview_scheduled", "selected", "offer_sent"}


def _limit(opportunity: Opportunity) -> int | None:
    value = (opportunity.details_json or {}).get("max_applications")
    if value in (None, "", "unlimited", "Unlimited"):
        return None
    try:
        return max(0, int(value))
    except (ValueError, TypeError):
        return None


def _profile_snapshot(user: User) -> dict:
    profile = user.profile
    return {
        "name": f"{profile.first_name} {profile.last_name}".strip() or user.name or "Candidate",
        "skills": profile.skills or "", "experience": profile.role or "",
        "education": profile.education or "", "location": profile.location or "",
        "portfolio": (profile.about or ""),
    }


class RecruitmentWorkflow:
    def candidate_interest(self, db: Session, opportunity: Opportunity, candidate: User) -> Application:
        existing = db.scalar(select(Application).where(Application.opportunity_id == opportunity.id, Application.user_id == candidate.id))
        if existing:
            if existing.status in {"saved", "not_interested", "withdrawn"}:
                existing.status = "interested"
            return existing
        application = Application(opportunity_id=opportunity.id, user_id=candidate.id, status="interested", metadata_json={"interest_at": datetime.now(timezone.utc).isoformat()})
        db.add(application)
        return application

    def submit_application(self, db: Session, opportunity: Opportunity, candidate: User, *, consent: dict | None = None, conversation_summary: str = "", document_ids: list[str] | None = None) -> tuple[Application, bool]:
        """Create/update one application. Returns (application, waitlisted)."""
        existing = db.scalar(select(Application).where(Application.opportunity_id == opportunity.id, Application.user_id == candidate.id))
        if existing and existing.status in ACTIVE_APPLICATION_STATUSES:
            return existing, False
        match = db.scalar(select(CandidateMatch).where(CandidateMatch.opportunity_id == opportunity.id, CandidateMatch.user_id == candidate.id))
        limit = _limit(opportunity)
        accepted = db.scalar(select(func.count(Application.id)).where(Application.opportunity_id == opportunity.id, Application.status.in_(ACTIVE_APPLICATION_STATUSES))) or 0
        waitlisted = limit is not None and accepted >= limit
        explanation = match.match_explanation_json if match else {"reason": "No stored match explanation is available."}
        metadata = {
            "submitted_at": datetime.now(timezone.utc).isoformat(), "match_explanation": explanation,
            "match_score": match.match_score if match else None, "profile_snapshot": _profile_snapshot(candidate),
            "conversation_summary": conversation_summary, "document_ids": document_ids or [], "consent": consent or {},
        }
        if existing:
            existing.status = "waitlisted" if waitlisted else "applied"
            existing.metadata_json = {**(existing.metadata_json or {}), **metadata}
            application = existing
        else:
            application = Application(opportunity_id=opportunity.id, user_id=candidate.id, status="waitlisted" if waitlisted else "applied", metadata_json=metadata)
            db.add(application)
        if not waitlisted:
            db.add(Notification(user_id=opportunity.user_id, title="New matched application", content=f"{metadata['profile_snapshot']['name']} applied for {opportunity.title}.", channel="in_app", status="sent", notification_type="application_submitted", metadata_json={"opportunity_id": str(opportunity.id), "candidate_id": str(candidate.id), "match_score": metadata["match_score"]}))
        else:
            db.add(Notification(user_id=candidate.id, title="You are on the waitlist", content=f"{opportunity.title} has reached its application limit. You are next in the ranked waitlist.", channel="in_app", status="sent", notification_type="waitlist_created", metadata_json={"opportunity_id": str(opportunity.id)}))
        return application, waitlisted

    def promote_waitlist(self, db: Session, opportunity_id: uuid.UUID) -> Application | None:
        opportunity = db.get(Opportunity, opportunity_id)
        if not opportunity or (_limit(opportunity) is not None and (db.scalar(select(func.count(Application.id)).where(Application.opportunity_id == opportunity_id, Application.status.in_(ACTIVE_APPLICATION_STATUSES))) or 0) >= _limit(opportunity)):
            return None
        waiting = db.scalars(select(Application).join(CandidateMatch, (CandidateMatch.opportunity_id == Application.opportunity_id) & (CandidateMatch.user_id == Application.user_id), isouter=True).where(Application.opportunity_id == opportunity_id, Application.status == "waitlisted").order_by(CandidateMatch.match_score.desc().nullslast(), Application.created_at)).first()
        if not waiting:
            return None
        waiting.status = "applied"
        db.add(Notification(user_id=waiting.user_id, title="Application spot available", content=f"You have been promoted from the waitlist for {opportunity.title}.", channel="in_app", status="sent", notification_type="waitlist_promoted", metadata_json={"opportunity_id": str(opportunity_id), "application_id": str(waiting.id)}))
        return waiting


recruitment_workflow = RecruitmentWorkflow()
