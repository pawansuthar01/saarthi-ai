"""Extensible notification queue with structured logging.

Only WhatsApp is enabled for the MVP. Logs all notification lifecycle events
for observability: queued, sent, ered, failed.
"""
import logging
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Notification, NotificationDelivery, NotificationPreference, Opportunity, User
from app.core.config import get_settings
from app.services.whatsapp_client import whatsapp_client

logger = logging.getLogger(__name__)
MAX_DAILY_MATCH_NOTIFICATIONS = 5
MAX_RETRIES = 3


# Complete notification type registry for autonomous recruitment workflow
NOTIFICATION_TYPES = {
    # Existing types
    "opportunity_match": "New opportunity matching your profile",
    "application_submitted": "Application submitted successfully",

    # Application lifecycle
    "application_received": "New application received",
    "application_accepted": "Application accepted",
    "application_rejected": "Application not selected",
    "application_withdrawn": "Application withdrawn",

    # Interview flow
    "interview_scheduled": "Interview scheduled",
    "interview_reminder": "Interview reminder",
    "interview_completed": "Interview completed",

    # Offer flow
    "offer_sent": "Job offer sent",
    "offer_accepted": "Offer accepted",
    "offer_declined": "Offer declined",

    # Waitlist
    "waitlist_created": "Added to waitlist",
    "waitlist_promoted": "Promoted from waitlist",
    "waitlist_expired": "Waitlist position expired",

    # Opportunity lifecycle
    "opportunity_published": "Opportunity published",
    "opportunity_closed": "Opportunity closed",
    "opportunity_paused": "Opportunity paused",

    # AI engagement
    "ai_engagement_initiated": "New opportunity recommendation",
    "qualification_complete": "Qualification completed",
    "document_verified": "Document verified",

    # Provider notifications
    "candidate_shortlisted": "Candidate shortlisted",
    "candidate_interested": "Candidate expressed interest",
    "new_matched_application": "New matched application",
}


class NotificationChannel(ABC):
    @abstractmethod
    def send(self, phone: str, message: str) -> str | None: ...


class WhatsAppChannel(NotificationChannel):
    def send(self, phone: str, message: str) -> str | None:
        return whatsapp_client.send_message(phone, message)


class NotificationService:
    def __init__(self) -> None:
        # Future Email/InApp channels plug in here; they are deliberately not registered.
        self._channels: dict[str, NotificationChannel] = {"whatsapp": WhatsAppChannel()}

    def queue_provider_event(self, db: Session, user: User, opportunity: Opportunity, event_type: str, title: str, content: str) -> Notification:
        """Persist an in-app event first; optional outbound channels are queued,
        never claimed delivered. This is safe to call in the publish transaction.
        """
        existing = db.scalar(select(Notification).where(
            Notification.user_id == user.id,
            Notification.notification_type == event_type,
            Notification.metadata_json["opportunity_id"].astext == str(opportunity.id),
        ))
        if existing:
            return existing
        notification = Notification(
            user_id=user.id, title=title, content=content, channel="in_app", status="sent",
            notification_type=event_type, metadata_json={"opportunity_id": str(opportunity.id)},
        )
        db.add(notification)
        # Email/WhatsApp are architecture-ready: if the user explicitly enables
        # a channel, create a pending queue row. The worker only sends channels
        # it actually implements and records failures instead of faking delivery.
        for channel in ("whatsapp", "email"):
            pref = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user.id, NotificationPreference.channel == channel, NotificationPreference.enabled.is_(True)))
            if pref:
                db.add(NotificationDelivery(
                    user_id=user.id, opportunity_id=opportunity.id, channel=channel,
                    notification_type=f"provider_{event_type}", status="pending",
                    payload_json={"message": content, "event_type": event_type},
                ))
        return notification

    def queue_opportunity_match(self, db: Session, user: User, opportunity: Opportunity, match: dict) -> NotificationDelivery | None:
        """Queue a WhatsApp notification for a matched candidate.

        Logs: notification_queued, notification_skipped (with reason).
        """
        preference = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == user.id, NotificationPreference.channel == "whatsapp"))
        if not user.phone or not preference or not preference.enabled:
            logger.debug("notification_skipped user_id=%s opportunity_id=%s reason=no_consent_or_phone", user.id, opportunity.id)
            return None  # no consent / invalid destination: never create/send unsolicited content
        allowed = {"Strong Match"} if preference.match_preference == "strong_only" else {"Strong Match", "Eligible Match"}
        if match["match_status"] not in allowed:
            logger.debug("notification_skipped user_id=%s opportunity_id=%s reason=match_status_not_allowed status=%s", user.id, opportunity.id, match["match_status"])
            return None
        existing = db.scalar(select(NotificationDelivery).where(NotificationDelivery.user_id == user.id, NotificationDelivery.opportunity_id == opportunity.id, NotificationDelivery.notification_type == "opportunity_match"))
        if existing:
            logger.debug("notification_skipped user_id=%s opportunity_id=%s reason=already_queued", user.id, opportunity.id)
            return existing
        today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        sent_count = db.scalar(select(func.count(NotificationDelivery.id)).where(NotificationDelivery.user_id == user.id, NotificationDelivery.channel == "whatsapp", NotificationDelivery.status.in_(["pending", "sent", "delivered"]), NotificationDelivery.created_at >= today)) or 0
        if sent_count >= MAX_DAILY_MATCH_NOTIFICATIONS:
            logger.debug("notification_skipped user_id=%s opportunity_id=%s reason=daily_limit_reached count=%d", user.id, opportunity.id, sent_count)
            return None
        explanation = match["explanation"]
        reasons = (explanation.get("matched_required") or []) + (explanation.get("matched_preferred") or [])
        opportunity_url = f"{get_settings().saarthi_app_base_url.rstrip('/')}/opportunities/{opportunity.id}"
        message = "New opportunity matching your profile\n\n{}\n{}\n\nMatch: {}%\n\nWhy it may be relevant:\n{}\n\nOpen Saarthi to view the full opportunity and decide whether you want to apply: {}".format(
            opportunity.title, opportunity.provider_name or "Saarthi Recruiter", round(match["match_score"]),
            "\n".join(f"• {item}" for item in reasons[:4]) or "• Matches your profile requirements", opportunity_url,
        )
        delivery = NotificationDelivery(user_id=user.id, opportunity_id=opportunity.id, channel="whatsapp", notification_type="opportunity_match", status="pending", payload_json={"message": message, "match_score": match["match_score"]})
        db.add(delivery)
        logger.info("notification_queued user_id=%s opportunity_id=%s channel=whatsapp match_score=%.2f", user.id, opportunity.id, match["match_score"])
        return delivery

    def queue_application_notification(
        self, db: Session, provider: User, application, match: dict | None = None
    ) -> Notification:
        """Notify provider with comprehensive candidate context when application is received.

        This is the enhanced notification for the autonomous recruitment workflow.
        """
        from app.db.models import Application, CandidateDocument

        opportunity = application.opportunity
        candidate = application.user
        candidate_profile = candidate.profile

        # Build candidate name
        candidate_name = f"{candidate_profile.first_name} {candidate_profile.last_name}".strip() if candidate_profile else ""
        if not candidate_name:
            candidate_name = candidate.name or f"Candidate #{str(candidate.id)[:4]}"

        # Get match explanation
        match_score = None
        match_explanation = {}
        if match:
            match_score = match.get("match_score")
            match_explanation = match.get("explanation", {})
        elif application.metadata_json:
            match_score = application.metadata_json.get("match_score")
            match_explanation = application.metadata_json.get("match_explanation", {})

        # Get verification status
        verified_skills = match_explanation.get("matched_required", [])

        # Get candidate availability
        qualification = application.metadata_json.get("qualification", {}) if application.metadata_json else {}
        availability = qualification.get("availability") or (candidate_profile.availability if candidate_profile else "")
        expected_compensation = qualification.get("expected_salary") or (candidate_profile.expected_salary if candidate_profile else "")

        # Check document availability
        resume_available = bool(candidate_profile and candidate_profile.resume_attachment_id)
        portfolio_available = bool(candidate_profile and candidate_profile.portfolio_url)

        # Get conversation summary
        conversation_summary = application.metadata_json.get("conversation_summary", "") if application.metadata_json else ""

        # Build notification content
        content_parts = [
            f"New application for {opportunity.title}",
            f"Candidate: {candidate_name}",
        ]
        if match_score:
            content_parts.append(f"Match Score: {round(match_score)}%")
        if verified_skills:
            content_parts.append(f"Verified Skills: {', '.join(verified_skills[:5])}")
        if availability:
            content_parts.append(f"Availability: {availability}")

        content = "\n".join(content_parts)

        # Create in-app notification
        notification = Notification(
            user_id=provider.id,
            title=f"New application: {candidate_name}",
            content=content,
            channel="in_app",
            status="sent",
            notification_type="new_matched_application",
            metadata_json={
                "opportunity_id": str(opportunity.id),
                "application_id": str(application.id),
                "candidate_id": str(candidate.id),
                "candidate_name": candidate_name,
                "match_score": match_score,
                "match_explanation": match_explanation,
                "verified_skills": verified_skills,
                "availability": availability,
                "expected_compensation": expected_compensation,
                "resume_available": resume_available,
                "portfolio_available": portfolio_available,
                "conversation_summary": conversation_summary,
                "quick_actions": [
                    {"label": "View Profile", "action": "view_profile"},
                    {"label": "Start Chat", "action": "start_chat"},
                    {"label": "Shortlist", "action": "shortlist"},
                    {"label": "Schedule Interview", "action": "schedule_interview"},
                ],
            },
        )
        db.add(notification)
        return notification

    def deliver_pending(self, db: Session, limit: int = 50) -> int:
        """Deliver pending notifications via WhatsApp.

        Logs: notification_sent, notification_failed, notification_retrying.
        """
        now = datetime.now(timezone.utc)
        deliveries = db.scalars(select(NotificationDelivery).where(NotificationDelivery.status.in_(["pending", "retrying"]), (NotificationDelivery.next_retry_at.is_(None) | (NotificationDelivery.next_retry_at <= now))).order_by(NotificationDelivery.created_at).limit(limit)).all()
        logger.info("deliver_pending started pending_count=%d", len(deliveries))
        delivered = 0
        for delivery in deliveries:
            if delivery.channel != "whatsapp":
                # Email delivery is intentionally not marked sent until an email
                # provider is configured. This preserves a truthful queue/audit.
                delivery.status, delivery.failure_code = "pending", "channel_not_configured"
                continue
            pref = db.scalar(select(NotificationPreference).where(NotificationPreference.user_id == delivery.user_id, NotificationPreference.channel == "whatsapp"))
            if not pref or not pref.enabled:
                delivery.status, delivery.failure_code = "opted_out", "consent_withdrawn"
                continue
            if not delivery.user.phone:
                delivery.status, delivery.failure_code = "failed", "invalid_number"
                continue
            try:
                delivery.attempt_count += 1
                delivery.provider_message_id = self._channels["whatsapp"].send(delivery.user.phone, delivery.payload_json["message"])
                delivery.status, delivery.failure_code, delivery.next_retry_at = "sent", None, None
                delivered += 1
                logger.info("notification_sent delivery_id=%s user_id=%s opportunity_id=%s", delivery.id, delivery.user_id, delivery.opportunity_id)
            except Exception as exc:
                text = str(exc).lower()
                permanent = any(value in text for value in ("invalid", "not configured", "opted out", "blocked"))
                if permanent or delivery.attempt_count >= MAX_RETRIES:
                    delivery.status, delivery.failure_code = "failed", "permanent" if permanent else "retry_exhausted"
                else:
                    delivery.status, delivery.failure_code = "retrying", "temporary"
                    delivery.next_retry_at = now + timedelta(minutes=2 ** delivery.attempt_count)
                logger.warning("WhatsApp delivery %s failed: %s", delivery.id, exc)
        db.commit()
        logger.info("deliver_pending completed delivered=%d", delivered)
        return delivered


notification_service = NotificationService()
