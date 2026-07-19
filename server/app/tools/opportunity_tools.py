from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import User
from app.opportunities.engine import opportunity_engine
from app.services.ingestion.lazy_refresh import lazy_refresh_manager
from app.tools.base import ToolContext


class SearchVerifiedOpportunitiesInput(BaseModel):
    query: str
    limit: int = Field(default=10, ge=1, le=20)
    offset: int = Field(default=0, ge=0, le=500)
    category: str | None = None
    location: str | None = None
    remote_only: bool = False


class SearchVerifiedOpportunitiesOutput(BaseModel):
    records: list[dict]
    refresh: dict = Field(default_factory=dict)


def search_verified_opportunities(
    db: Session,
    user: User,
    payload: SearchVerifiedOpportunitiesInput,
    tool_context: ToolContext,
) -> dict:
    filters = {
        "category": payload.category,
        "location": payload.location,
        "remote_only": payload.remote_only,
    }
    records = opportunity_engine.search(
        db,
        payload.query,
        tool_context.context,
        limit=payload.limit,
        offset=payload.offset,
        filters=filters,
        user=user,
    )
    categories = [payload.category] if payload.category else []
    refresh = lazy_refresh_manager.refresh_if_needed(
        db,
        categories=categories,
        query=payload.query,
        has_results=bool(records),
        offset=payload.offset,
    )
    if refresh["status"] in {"refreshed", "refreshed_by_peer"}:
        records = opportunity_engine.search(db, payload.query, tool_context.context, limit=payload.limit, offset=payload.offset, filters=filters, user=user)
    return {"records": records, "refresh": refresh}


CATEGORY_TOOL_CATEGORIES: dict[str, list[str]] = {
    "search_government_schemes": ["scheme", "government_scheme"],
    "search_scholarships": ["scholarship"],
    "search_jobs": ["govt_job", "private_job"],
    "search_internships": ["internship"],
    "search_hackathons": ["hackathon"],
    "search_fellowships": ["fellowship"],
    "search_startup_grants": ["grant", "startup_grant"],
    "search_skill_programs": ["skill_program"],
}


def make_category_search_handler(categories: list[str]):
    """Build a named, constrained search tool without duplicating search logic."""

    def handler(
        db: Session,
        user: User,
        payload: SearchVerifiedOpportunitiesInput,
        tool_context: ToolContext,
    ) -> dict:
        filters = {
            "categories": categories,
            "location": payload.location,
            "remote_only": payload.remote_only,
        }
        records = opportunity_engine.search(
            db,
            payload.query,
            tool_context.context,
            limit=payload.limit,
            offset=payload.offset,
            filters=filters,
            user=user,
        )
        refresh = lazy_refresh_manager.refresh_if_needed(
            db,
            categories=categories,
            query=payload.query,
            has_results=bool(records),
            offset=payload.offset,
        )
        if refresh["status"] in {"refreshed", "refreshed_by_peer"}:
            records = opportunity_engine.search(db, payload.query, tool_context.context, limit=payload.limit, offset=payload.offset, filters=filters, user=user)
        return {"records": records, "refresh": refresh}

    return handler
