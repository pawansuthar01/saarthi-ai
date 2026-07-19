"""Transparent, category-scoped source refresh for opportunity searches."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
import time

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db.models import CategoryRefresh, Opportunity, OpportunityCategory
from app.services.ingestion.base import BaseIngestor
from app.services.ingestion.fellowships import FellowshipIngestor
from app.services.ingestion.government_schemes import GovernmentSchemeIngestor
from app.services.ingestion.hackathons import HackathonIngestor
from app.services.ingestion.jobs import JobIngestor
from app.services.ingestion.scholarships import ScholarshipIngestor
from app.services.ingestion.startup_grants import StartupGrantIngestor


RefreshFactory = Callable[[str], BaseIngestor]


def _jobs(_: str) -> BaseIngestor:
    return JobIngestor()


REFRESH_FACTORIES: dict[str, RefreshFactory] = {
    "scheme": lambda query: GovernmentSchemeIngestor(keyword=query, size=10),
    "government_scheme": lambda query: GovernmentSchemeIngestor(keyword=query, size=10),
    "scholarship": lambda _query: ScholarshipIngestor(),
    "govt_job": _jobs,
    "hackathon": lambda _query: HackathonIngestor(),
    "fellowship": lambda _query: FellowshipIngestor(),
    "grant": lambda _query: StartupGrantIngestor(),
    "startup_grant": lambda _query: StartupGrantIngestor(),
}

REFRESH_CATEGORY_ALIASES = {
    "government_scheme": "scheme",
    "startup_grant": "grant",
}

# Successful data is cached for this duration. Configuration failures are also
# cached briefly so a missing credential cannot create a request storm.
REFRESH_TTL_HOURS = {
    "govt_job": 12,
    "private_job": 12,
    "internship": 12,
    "hackathon": 12,
}
DEFAULT_TTL_HOURS = 24
FAILURE_COOLDOWN_MINUTES = 60
PEER_REFRESH_WAIT_SECONDS = 5
PEER_REFRESH_POLL_SECONDS = 0.1


class LazyRefreshManager:
    def refresh_if_needed(
        self,
        db: Session,
        *,
        categories: list[str],
        query: str,
        has_results: bool,
        offset: int,
    ) -> dict:
        # Pagination should read the stable result set; it must not trigger new source work.
        if offset > 0 or not categories:
            return {"status": "not_needed"}

        refresh_categories = list(dict.fromkeys(REFRESH_CATEGORY_ALIASES.get(category, category) for category in categories))
        refresh_statuses = [self._refresh_category_if_needed(db, category, query, has_results) for category in refresh_categories]
        if any(status["status"] in {"refreshed", "refreshed_by_peer"} for status in refresh_statuses):
            return {"status": "refreshed", "categories": refresh_statuses}
        if any(status["status"] == "in_progress" for status in refresh_statuses):
            return {"status": "in_progress", "categories": refresh_statuses}
        if any(status["status"] == "unavailable" for status in refresh_statuses):
            return {"status": "unavailable", "categories": refresh_statuses}
        return {"status": "fresh", "categories": refresh_statuses}

    def _refresh_category_if_needed(self, db: Session, category: str, query: str, has_results: bool) -> dict:
        now = datetime.now(timezone.utc)
        state = db.scalar(select(CategoryRefresh).where(CategoryRefresh.category == category))
        if state and state.next_allowed_at and state.next_allowed_at > now:
            return {"category": category, "status": "fresh" if state.status == "completed" else "unavailable"}

        latest = db.scalar(
            select(func.max(Opportunity.last_verified_at))
            .join(OpportunityCategory, Opportunity.category_id == OpportunityCategory.id)
            .where(
                OpportunityCategory.slug == category,
                Opportunity.status == "active",
                Opportunity.verified.is_(True),
            )
        )
        ttl = timedelta(hours=REFRESH_TTL_HOURS.get(category, DEFAULT_TTL_HOURS))
        if has_results and latest and latest >= now - ttl:
            return {"category": category, "status": "fresh"}

        factory = REFRESH_FACTORIES.get(category)
        if not factory:
            return {"category": category, "status": "unavailable"}

        # Postgres advisory locks coordinate refreshes across every server process.
        lock_key = f"saarthi:lazy-refresh:{category}"
        locked = bool(db.scalar(select(func.pg_try_advisory_lock(func.hashtext(lock_key)))))
        if not locked:
            return self._wait_for_peer_refresh(db, category)

        try:
            db.expire_all()
            state = db.scalar(select(CategoryRefresh).where(CategoryRefresh.category == category).with_for_update())
            if state and state.next_allowed_at and state.next_allowed_at > now:
                return {"category": category, "status": "fresh" if state.status == "completed" else "unavailable"}
            if not state:
                state = CategoryRefresh(category=category)
                db.add(state)
                db.flush()

            state.last_attempt_at = now
            run = factory(query).run(db)
            state.status = run.status
            if run.status == "completed":
                state.last_success_at = now
                state.next_allowed_at = now + ttl
                state.error = ""
                db.commit()
                return {"category": category, "status": "refreshed", "saved": run.saved_count}

            state.next_allowed_at = now + timedelta(minutes=FAILURE_COOLDOWN_MINUTES)
            state.error = run.error_log[:1000]
            db.commit()
            return {"category": category, "status": "unavailable"}
        finally:
            db.execute(select(func.pg_advisory_unlock(func.hashtext(lock_key))))
            db.commit()

    def _wait_for_peer_refresh(self, db: Session, category: str) -> dict:
        """Let the peer finish, then let this request use its normalized DB data."""
        deadline = time.monotonic() + PEER_REFRESH_WAIT_SECONDS
        while time.monotonic() < deadline:
            time.sleep(PEER_REFRESH_POLL_SECONDS)
            db.expire_all()
            state = db.scalar(select(CategoryRefresh).where(CategoryRefresh.category == category))
            if not state or not state.next_allowed_at:
                continue
            if state.status == "completed":
                return {"category": category, "status": "refreshed_by_peer"}
            return {"category": category, "status": "unavailable"}
        return {"category": category, "status": "in_progress"}


lazy_refresh_manager = LazyRefreshManager()
