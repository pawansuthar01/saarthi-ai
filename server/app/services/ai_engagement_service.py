"""AI Engagement Service for autonomous candidate outreach.

This service proactively engages matched candidates through:
1. Auto-chat mode: Creates a new conversation with AI-initiated message
2. Notification-link mode: Sends notification with link to start conversation

The engagement is triggered after matching engine finds eligible candidates.
"""
import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    AIEngagementLog, CandidateMatch, Chat, Message, Notification,
    NotificationDelivery, NotificationPreference, Opportunity, User,
)
from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Rate limits
MAX_DAILY_ENGAGEMENTS = 5  # Max AI-initiated conversations per user per day
MAX_ENGAGEMENTS_PER_OPPORTUNITY = 1  # Only engage once per opportunity
ENGAGEMENT_COOLDOWN_HOURS = 24  # Cooldown between re-engaging same user


class AIEngagementService:
    """Proactively engages candidates when opportunities match their profile."""

    def should_engage_candidate(
        self, db: Session, user: User, opportunity: Opportunity, match: dict
    ) -> tuple[bool, str]:
        """Check if we should engage this candidate.

        Returns (should_engage, reason).
        """
        # 1. Check if match quality is sufficient
        match_status = match.get("match_status", "")
        if match_status not in {"Strong Match", "Eligible Match"}:
            return False, f"Match status '{match_status}' is not strong enough"

        # 2. Check notification preferences
        preference = db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user.id,
                NotificationPreference.channel == "whatsapp",  # Primary channel
            )
        )

        if not preference or not preference.enabled:
            return False, "User has not enabled notifications"

        # Check match preference (strong_only vs strong_and_eligible)
        if preference.match_preference == "strong_only" and match_status != "Strong Match":
            return False, "User only wants Strong Match notifications"

        # 3. Check if already engaged for this opportunity
        existing_engagement = db.scalar(
            select(AIEngagementLog).where(
                AIEngagementLog.user_id == user.id,
                AIEngagementLog.opportunity_id == opportunity.id,
            )
        )
        if existing_engagement:
            return False, "Already engaged for this opportunity"

        # 4. Check daily rate limit
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        daily_count = db.scalar(
            select(func.count(AIEngagementLog.id)).where(
                AIEngagementLog.user_id == user.id,
                AIEngagementLog.created_at >= today_start,
            )
        ) or 0

        if daily_count >= MAX_DAILY_ENGAGEMENTS:
            return False, f"Daily engagement limit ({MAX_DAILY_ENGAGEMENTS}) reached"

        # 5. Check cooldown (don't overwhelm user with too many in short time)
        cooldown_start = datetime.now(timezone.utc) - timedelta(hours=ENGAGEMENT_COOLDOWN_HOURS)
        recent_count = db.scalar(
            select(func.count(AIEngagementLog.id)).where(
                AIEngagementLog.user_id == user.id,
                AIEngagementLog.created_at >= cooldown_start,
            )
        ) or 0

        if recent_count >= 3:  # Max 3 engagements in cooldown period
            return False, "Too many recent engagements, in cooldown"

        # 6. Check if user declined similar opportunities recently
        from app.db.models import Memory
        declined_memory = db.scalar(
            select(Memory).where(
                Memory.user_id == user.id,
                Memory.scope == "global",
                Memory.key == "declined_opportunities",
            )
        )
        if declined_memory and str(opportunity.id) in declined_memory.value:
            return False, "User previously declined this opportunity"

        return True, "OK"

    def get_engagement_mode(self, db: Session, user: User) -> str:
        """Get user's preferred engagement mode.

        Returns 'auto_chat' or 'notification_link'.
        """
        preference = db.scalar(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user.id,
                NotificationPreference.channel == "whatsapp",
            )
        )

        if preference and hasattr(preference, 'engagement_mode'):
            return preference.engagement_mode or "auto_chat"

        return "auto_chat"  # Default

    def generate_interest_inquiry(
        self, opportunity: Opportunity, match_explanation: dict
    ) -> str:
        """Generate a conversational message asking about interest.

        This is the AI's opening message when initiating contact.
        """
        title = opportunity.title
        company = opportunity.provider_name or "a company"
        location = opportunity.location or "flexible location"
        work_mode = opportunity.work_mode or ""
        salary = opportunity.salary

        # Build match reasons
        matched_skills = match_explanation.get("matched_required", [])[:3]
        reasons = []
        if matched_skills:
            reasons.append(f"your skills in {', '.join(matched_skills)}")

        reason_text = ""
        if reasons:
            reason_text = f" It looks like a great match because of {reasons[0]}."

        # Build the message
        message_parts = [
            f"Hi! I found a **{title}** opportunity at **{company}** that closely matches your profile.",
        ]

        if reason_text:
            message_parts.append(reason_text)

        details = []
        if location:
            details.append(f"Location: {location}")
        if work_mode:
            details.append(f"Work mode: {work_mode}")
        if salary:
            details.append(f"Compensation: {salary}")

        if details:
            message_parts.append("\n\n" + " | ".join(details))

        message_parts.append("\n\nWould you like to know more about this opportunity?")

        return "".join(message_parts)

    def initiate_auto_chat(
        self,
        db: Session,
        user: User,
        opportunity: Opportunity,
        match: dict,
    ) -> Chat | None:
        """Create a new chat with AI-initiated message about the opportunity.

        This is used when engagement_mode is 'auto_chat'.
        """
        try:
            # Create new chat
            chat = Chat(
                user_id=user.id,
                title=f"{opportunity.title} - Opportunity Match",
                summary=f"AI-initiated conversation about {opportunity.title} at {opportunity.provider_name or 'company'}",
                intent="opportunity_engagement",
            )
            db.add(chat)
            db.flush()

            # Generate AI message
            ai_message = self.generate_interest_inquiry(
                opportunity, match.get("explanation", {})
            )

            # Create AI message
            message = Message(
                chat_id=chat.id,
                user_id=user.id,
                sender="assistant",
                content=ai_message,
                blocks_json=[
                    {
                        "type": "opportunity_card",
                        "data": {
                            "id": str(opportunity.id),
                            "title": opportunity.title,
                            "company": opportunity.provider_name or "Company",
                            "location": opportunity.location,
                            "salary": opportunity.salary,
                            "work_mode": opportunity.work_mode,
                            "match_score": match.get("match_score", 0),
                            "match_status": match.get("match_status", ""),
                        },
                    },
                    {
                        "type": "quick_replies",
                        "data": {
                            "options": [
                                {"label": "Yes, tell me more", "value": "interested"},
                                {"label": "Not interested", "value": "decline"},
                                {"label": "Save for later", "value": "save"},
                            ]
                        },
                    },
                ],
            )
            db.add(message)

            # Log engagement
            engagement_log = AIEngagementLog(
                user_id=user.id,
                opportunity_id=opportunity.id,
                engagement_type="auto_chat",
                chat_id=chat.id,
                match_score=match.get("match_score", 0),
                match_status=match.get("match_status", ""),
                response_status="pending",
            )
            db.add(engagement_log)

            # Create in-app notification
            notification = Notification(
                user_id=user.id,
                title=f"New opportunity match: {opportunity.title}",
                content=f"We found a {match.get('match_status', 'matching')} opportunity for you at {opportunity.provider_name or 'a company'}. Tap to learn more.",
                channel="in_app",
                status="sent",
                notification_type="ai_engagement_initiated",
                metadata_json={
                    "opportunity_id": str(opportunity.id),
                    "chat_id": str(chat.id),
                    "match_score": match.get("match_score", 0),
                },
            )
            db.add(notification)

            db.commit()
            logger.info(
                "AI engagement initiated: user=%s, opportunity=%s, chat=%s",
                user.id, opportunity.id, chat.id
            )

            return chat

        except Exception as exc:
            db.rollback()
            logger.error("Failed to initiate auto_chat: %s", exc, exc_info=True)
            return None

    def initiate_notification_link(
        self,
        db: Session,
        user: User,
        opportunity: Opportunity,
        match: dict,
    ) -> Notification | None:
        """Send notification with link to start conversation.

        This is used when engagement_mode is 'notification_link'.
        """
        try:
            # Create in-app notification with deep link
            app_url = get_settings().saarthi_app_base_url.rstrip('/')
            opportunity_url = f"{app_url}/opportunities/{opportunity.id}"

            matched_skills = match.get("explanation", {}).get("matched_required", [])[:3]
            skill_text = ""
            if matched_skills:
                skill_text = f" Matches your skills: {', '.join(matched_skills)}."

            notification = Notification(
                user_id=user.id,
                title=f"New opportunity: {opportunity.title}",
                content=f"Found a {match.get('match_status', 'matching')} opportunity at {opportunity.provider_name or 'company'}.{skill_text} Tap to start a conversation.",
                channel="in_app",
                status="sent",
                notification_type="ai_engagement_initiated",
                metadata_json={
                    "opportunity_id": str(opportunity.id),
                    "match_score": match.get("match_score", 0),
                    "action_url": opportunity_url,
                    "engagement_mode": "notification_link",
                },
            )
            db.add(notification)

            # Log engagement
            engagement_log = AIEngagementLog(
                user_id=user.id,
                opportunity_id=opportunity.id,
                engagement_type="notification_link",
                chat_id=None,
                match_score=match.get("match_score", 0),
                match_status=match.get("match_status", ""),
                response_status="pending",
            )
            db.add(engagement_log)

            db.commit()
            logger.info(
                "Notification-link engagement sent: user=%s, opportunity=%s",
                user.id, opportunity.id
            )

            return notification

        except Exception as exc:
            db.rollback()
            logger.error("Failed to send notification_link: %s", exc, exc_info=True)
            return None

    def engage_candidate(
        self,
        db: Session,
        user: User,
        opportunity: Opportunity,
        match: dict,
    ) -> dict:
        """Main entry point to engage a matched candidate.

        Checks eligibility and uses the appropriate engagement mode.
        """
        # Check if we should engage
        should_engage, reason = self.should_engage_candidate(db, user, opportunity, match)
        if not should_engage:
            return {
                "engaged": False,
                "reason": reason,
            }

        # Get engagement mode
        mode = self.get_engagement_mode(db, user)

        if mode == "auto_chat":
            chat = self.initiate_auto_chat(db, user, opportunity, match)
            return {
                "engaged": True,
                "mode": "auto_chat",
                "chat_id": str(chat.id) if chat else None,
            }
        else:
            notification = self.initiate_notification_link(db, user, opportunity, match)
            return {
                "engaged": True,
                "mode": "notification_link",
                "notification_id": str(notification.id) if notification else None,
            }

    def engage_all_matches(
        self,
        db: Session,
        opportunity: Opportunity,
        matches: list[dict],
        max_engagements: int = 50,
    ) -> dict:
        """Engage all eligible matched candidates for an opportunity.

        Called after matching engine completes.
        """
        engaged_count = 0
        skipped_count = 0
        errors = []

        for match in matches[:max_engagements]:
            try:
                user_id = uuid.UUID(match["user_id"])
                user = db.get(User, user_id)
                if not user:
                    skipped_count += 1
                    continue

                result = self.engage_candidate(db, user, opportunity, match)
                if result.get("engaged"):
                    engaged_count += 1
                else:
                    skipped_count += 1

            except Exception as exc:
                errors.append(str(exc))
                skipped_count += 1

        return {
            "engaged_count": engaged_count,
            "skipped_count": skipped_count,
            "total_matches": len(matches),
            "errors": errors[:5],  # Limit error reporting
        }

    def mark_engagement_opened(self, db: Session, user_id: uuid.UUID, opportunity_id: uuid.UUID) -> None:
        """Mark an engagement as opened when user views the chat or notification."""
        engagement = db.scalar(
            select(AIEngagementLog).where(
                AIEngagementLog.user_id == user_id,
                AIEngagementLog.opportunity_id == opportunity_id,
            )
        )
        if engagement and engagement.response_status == "pending":
            engagement.response_status = "opened"
            engagement.opened_at = datetime.now(timezone.utc)
            db.commit()

    def mark_engagement_responded(
        self,
        db: Session,
        user_id: uuid.UUID,
        opportunity_id: uuid.UUID,
        response: str,  # "interested", "declined", "saved"
    ) -> None:
        """Mark engagement as responded when user takes action."""
        engagement = db.scalar(
            select(AIEngagementLog).where(
                AIEngagementLog.user_id == user_id,
                AIEngagementLog.opportunity_id == opportunity_id,
            )
        )
        if engagement:
            engagement.response_status = response
            engagement.responded_at = datetime.now(timezone.utc)
            db.commit()


# Singleton instance
ai_engagement_service = AIEngagementService()
