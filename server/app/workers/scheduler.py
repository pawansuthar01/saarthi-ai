from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.ingestion import INGESTORS


def run_source(source_key: str) -> None:
    ingestor_cls = INGESTORS[source_key]
    with SessionLocal() as db:
        ingestor_cls().run(db)


def dispatch_whatsapp_notifications() -> None:
    """Separate delivery worker: candidate matching never depends on WhatsApp."""
    from app.services.notification_service import notification_service
    with SessionLocal() as db:
        notification_service.deliver_pending(db)


def run_waitlist_promoter() -> None:
    """Promote waitlisted candidates when application slots become available."""
    from app.workers.waitlist_promoter import promote_waitlisted_applications
    with SessionLocal() as db:
        promote_waitlisted_applications(db)


def run_waitlist_cleanup() -> None:
    """Clean up old waitlisted applications that have expired."""
    from app.workers.waitlist_promoter import cleanup_expired_waitlist
    with SessionLocal() as db:
        cleanup_expired_waitlist(db, days_old=30)


def create_scheduler() -> BackgroundScheduler | None:
    settings = get_settings()
    if not settings.enable_scheduler:
        return None

    scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    scheduler.add_job(lambda: run_source("myscheme"), "interval", hours=24, id="ingest_myscheme", replace_existing=True)
    scheduler.add_job(lambda: run_source("scholarships"), "interval", hours=24, id="ingest_scholarships", replace_existing=True)
    scheduler.add_job(lambda: run_source("jobs"), "interval", hours=12, id="ingest_jobs", replace_existing=True)
    scheduler.add_job(lambda: run_source("hackathons"), "interval", hours=12, id="ingest_hackathons", replace_existing=True)
    scheduler.add_job(lambda: run_source("fellowships"), "interval", hours=24, id="ingest_fellowships", replace_existing=True)
    scheduler.add_job(lambda: run_source("startup_grants"), "interval", hours=24, id="ingest_startup_grants", replace_existing=True)
    scheduler.add_job(dispatch_whatsapp_notifications, "interval", minutes=2, id="dispatch_whatsapp_notifications", replace_existing=True)

    # Autonomous recruitment workflow jobs
    scheduler.add_job(run_waitlist_promoter, "interval", minutes=5, id="waitlist_promoter", replace_existing=True)
    scheduler.add_job(run_waitlist_cleanup, "interval", hours=24, id="waitlist_cleanup", replace_existing=True)

    return scheduler
