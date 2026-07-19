"""Waitlist Promoter Worker.

Scheduled job that promotes waitlisted candidates when application slots become available.
Runs periodically to check for withdrawn applications and promote next in queue.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Application, Notification, Opportunity
from app.db.session import SessionLocal
from app.services.recruitment_workflow import ACTIVE_APPLICATION_STATUSES

logger = logging.getLogger(__name__)


def _get_application_limit(opportunity: Opportunity) -> int | None:
    """Get application limit from opportunity details."""
    value = (opportunity.details_json or {}).get("max_applications")
    if value in (None, "", "unlimited", "Unlimited"):
        return None
    try:
        return max(0, int(value))
    except (ValueError, TypeError):
        return None


def promote_waitlisted_applications(db: Session | None = None) -> dict:
    """Check all opportunities for available slots and promote waitlisted candidates.

    This runs as a scheduled job to handle edge cases where promotions weren't
    triggered immediately (e.g., bulk withdrawals, manual status changes).

    Returns:
        dict with counts of opportunities checked and promotions made
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        # Find opportunities with waitlisted applications
        opportunities_with_waitlist = db.scalars(
            select(Opportunity).where(
                Opportunity.status.in_(["active", "provider_published"]),
                Opportunity.id.in_(
                    select(Application.opportunity_id).where(
                        Application.status == "waitlisted"
                    ).distinct()
                )
            )
        ).all()

        checked = 0
        promoted = 0

        for opportunity in opportunities_with_waitlist:
            checked += 1
            limit = _get_application_limit(opportunity)

            if limit is None:
                # No limit means all waitlisted should be promoted
                waitlisted = db.scalars(
                    select(Application).where(
                        Application.opportunity_id == opportunity.id,
                        Application.status == "waitlisted",
                    )
                ).all()

                for app in waitlisted:
                    app.status = "applied"
                    db.add(Notification(
                        user_id=app.user_id,
                        title="Application promoted",
                        content=f"Your application for {opportunity.title} is now active!",
                        channel="in_app",
                        status="sent",
                        notification_type="waitlist_promoted",
                        metadata_json={
                            "opportunity_id": str(opportunity.id),
                            "application_id": str(app.id),
                        },
                    ))
                    promoted += 1
                continue

            # Count active applications
            active_count = db.scalar(
                select(func.count(Application.id)).where(
                    Application.opportunity_id == opportunity.id,
                    Application.status.in_(ACTIVE_APPLICATION_STATUSES),
                )
            ) or 0

            # Calculate available slots
            available_slots = limit - active_count

            if available_slots <= 0:
                continue

            # Get waitlisted applications ordered by match score and created_at
            from app.db.models import CandidateMatch

            waitlisted = db.scalars(
                select(Application).join(
                    CandidateMatch,
                    (CandidateMatch.opportunity_id == Application.opportunity_id) &
                    (CandidateMatch.user_id == Application.user_id),
                    isouter=True,
                ).where(
                    Application.opportunity_id == opportunity.id,
                    Application.status == "waitlisted",
                ).order_by(
                    CandidateMatch.match_score.desc().nullslast(),
                    Application.created_at,
                ).limit(available_slots)
            ).all()

            for app in waitlisted:
                app.status = "applied"
                db.add(Notification(
                    user_id=app.user_id,
                    title="Application spot available!",
                    content=f"You've been promoted from the waitlist for {opportunity.title}. Your application is now active!",
                    channel="in_app",
                    status="sent",
                    notification_type="waitlist_promoted",
                    metadata_json={
                        "opportunity_id": str(opportunity.id),
                        "application_id": str(app.id),
                        "promoted_at": datetime.now(timezone.utc).isoformat(),
                    },
                ))
                promoted += 1

                logger.info(
                    "Waitlist promotion: user=%s, opportunity=%s",
                    app.user_id, opportunity.id
                )

        db.commit()

        result = {
            "opportunities_checked": checked,
            "applications_promoted": promoted,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if promoted > 0:
            logger.info("Waitlist promoter completed: %s", result)

        return result

    except Exception as exc:
        db.rollback()
        logger.error("Waitlist promoter failed: %s", exc, exc_info=True)
        return {
            "error": str(exc),
            "opportunities_checked": 0,
            "applications_promoted": 0,
        }

    finally:
        if close_session:
            db.close()


def cleanup_expired_waitlist(db: Session | None = None, days_old: int = 30) -> dict:
    """Clean up old waitlisted applications that have been waiting too long.

    After 30 days (configurable), move them to 'expired' status and notify user.
    """
    from datetime import timedelta

    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days_old)

        old_waitlisted = db.scalars(
            select(Application).where(
                Application.status == "waitlisted",
                Application.created_at < cutoff,
            )
        ).all()

        expired_count = 0
        for app in old_waitlisted:
            app.status = "expired"
            db.add(Notification(
                user_id=app.user_id,
                title="Waitlist application expired",
                content=f"Your waitlisted application for {app.opportunity.title} has expired after {days_old} days.",
                channel="in_app",
                status="sent",
                notification_type="waitlist_expired",
                metadata_json={
                    "opportunity_id": str(app.opportunity_id),
                    "application_id": str(app.id),
                },
            ))
            expired_count += 1

        db.commit()

        return {
            "expired_count": expired_count,
            "days_threshold": days_old,
        }

    except Exception as exc:
        db.rollback()
        logger.error("Waitlist cleanup failed: %s", exc, exc_info=True)
        return {"error": str(exc), "expired_count": 0}

    finally:
        if close_session:
            db.close()
