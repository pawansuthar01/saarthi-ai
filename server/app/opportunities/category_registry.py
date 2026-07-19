"""Configuration-driven provider opportunity taxonomy.

The registry is deliberately independent from the UI and database seed state.  A
new type is added here (or loaded from a future admin configuration) and the
draft service will create the matching database category on first use.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import OpportunityCategory


@dataclass(frozen=True)
class OpportunityType:
    slug: str
    name: str
    family: str
    aliases: tuple[str, ...] = ()
    publish_required: tuple[str, ...] = ("title", "description")


def _type(slug: str, name: str, family: str, *aliases: str) -> OpportunityType:
    return OpportunityType(slug, name, family, aliases)


# This is one source of truth for provider creation.  Slugs are stable API/data
# identifiers; labels and aliases are natural-language affordances for the AI.
OPPORTUNITY_TYPES: tuple[OpportunityType, ...] = (
    _type("job", "Job", "employment", "jobs", "vacancy", "hiring"),
    _type("internship", "Internship", "internships", "intern"),
    _type("apprenticeship", "Apprenticeship", "apprentice"),
    _type("part_time_job", "Part-Time Job", "part time", "part-time"),
    _type("full_time_job", "Full-Time Job", "full time", "full-time", "permanent role"),
    _type("contract_work", "Contract Work", "contract", "contract role"),
    _type("freelance_project", "Freelance Project", "freelance", "freelancer", "project"),
    _type("consulting_gig", "Consulting Gig", "consultant", "consulting"),
    _type("hourly_project", "Hourly Project", "hourly", "hours per week"),
    _type("remote_gig", "Remote Gig", "remote gig"),
    _type("temporary_work", "Temporary Work", "temporary", "short term"),
    _type("commission_based_work", "Commission-Based Work", "commission", "commission based"),
    _type("startup_cofounder_search", "Startup Co-founder Search", "cofounder", "co-founder", "startup cto"),
    _type("startup_hiring", "Startup Hiring", "startup hire"),
    _type("startup_project", "Startup Project", "startup project"),
    _type("equity_opportunity", "Equity Opportunity", "equity", "esop"),
    _type("scholarship", "Scholarship", "scholarships"),
    _type("fellowship", "Fellowship", "fellowships"),
    _type("research_program", "Research Program", "research", "research programme"),
    _type("campus_ambassador_program", "Campus Ambassador Program", "campus ambassador"),
    _type("government_scheme", "Government Scheme", "scheme", "yojana", "welfare scheme"),
    _type("government_grant", "Government Grant", "government grant"),
    _type("government_job", "Government Job", "govt job", "government jobs"),
    _type("skill_development_program", "Skill Development Program", "skill program", "training program"),
    _type("hackathon", "Hackathon", "hackathons"),
    _type("competition", "Competition", "competitions", "contest"),
    _type("challenge", "Challenge", "challenges"),
    _type("bootcamp", "Bootcamp", "boot camp"),
    _type("workshop", "Workshop", "workshops"),
    _type("startup_grant", "Startup Grant", "startup grant"),
    _type("innovation_grant", "Innovation Grant", "innovation grant"),
    _type("accelerator_program", "Accelerator Program", "accelerator"),
    _type("incubator_program", "Incubator Program", "incubator"),
    _type("volunteer_opportunity", "Volunteer Opportunity", "volunteer", "volunteering"),
    _type("ngo_project", "NGO Project", "ngo"),
    _type("mentorship_program", "Mentorship Program", "mentor", "mentorship"),
    _type("speaking_opportunity", "Speaking Opportunity", "speaking", "speaker"),
    _type("collaboration_request", "Collaboration Request", "collaboration", "collaborator"),
    _type("custom_opportunity", "Custom Opportunity", "custom", "other"),
)


def normalise_type(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (value or "").strip().lower()).strip("_")


_LOOKUP = {
    normalise_type(term): definition
    for definition in OPPORTUNITY_TYPES
    for term in (definition.slug, definition.name, *definition.aliases)
}


def resolve_type(value: str) -> OpportunityType | None:
    """Resolve a configured type without guessing unsupported data."""
    key = normalise_type(value)
    return _LOOKUP.get(key)


def configured_types() -> Iterable[OpportunityType]:
    return OPPORTUNITY_TYPES


def ensure_category(db: Session, opportunity_type: OpportunityType) -> OpportunityCategory:
    category = db.scalar(select(OpportunityCategory).where(OpportunityCategory.slug == opportunity_type.slug))
    if category:
        if category.name != opportunity_type.name:
            category.name = opportunity_type.name
        return category
    category = OpportunityCategory(slug=opportunity_type.slug, name=opportunity_type.name)
    db.add(category)
    db.flush()
    return category

