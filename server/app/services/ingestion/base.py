import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    EligibilityRule,
    IngestionRun,
    Opportunity,
    OpportunityCategory,
    OpportunitySource,
    OpportunityTag,
    RequiredDocument,
    SourceSnapshot,
    State,
    Tag,
)


@dataclass
class NormalizedOpportunity:
    title: str
    description: str
    category_slug: str
    source_name: str
    source_type: str
    source_url: str
    base_url: str
    official_apply_url: str = ""
    official_website_url: str = ""
    provider_name: str = ""
    eligibility_text: str = ""
    income_limit: str = ""
    benefits: str = ""
    state: str | None = None
    deadline: datetime | None = None
    location: str = ""
    salary: str = ""
    qualification: str = ""
    experience: str = ""
    documents: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    verified: bool = True
    manually_verified: bool = False
    verification_method: str = "official_api"
    status: str = "active"
    last_verified_at: datetime | None = None
    raw: dict | None = None

    @property
    def normalized_text(self) -> str:
        return "\n".join(
            [
                self.title,
                self.description,
                self.eligibility_text,
                self.benefits,
                self.provider_name,
                self.state or "",
                self.location,
                " ".join(self.tags),
            ]
        ).strip()


class SourceUnavailableError(RuntimeError):
    pass


class SourceConfigurationRequired(SourceUnavailableError):
    """The source is supported by the catalog but needs credentials, an export, or approval."""

    pass


class BaseIngestor:
    source_name = ""
    source_type = ""
    base_url = ""
    category_slug = ""

    def fetch(self) -> list[dict]:
        raise NotImplementedError

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        raise NotImplementedError

    def run(self, db: Session) -> IngestionRun:
        run = IngestionRun(source_name=self.source_name, status="started")
        db.add(run)
        db.commit()
        db.refresh(run)

        try:
            raw_items = self.fetch()
            run.fetched_count = len(raw_items)
            saved = 0
            for raw in raw_items:
                normalized = self.normalize(raw)
                if not normalized:
                    continue
                self.upsert(db, normalized)
                saved += 1
            run.saved_count = saved
            run.status = "completed"
        except SourceUnavailableError as exc:
            run.status = "requires_configuration"
            run.error_log = str(exc)
        except Exception as exc:
            run.status = "failed"
            run.error_count += 1
            run.error_log = str(exc)
        finally:
            db.commit()
            db.refresh(run)
        return run

    def upsert(self, db: Session, item: NormalizedOpportunity) -> Opportunity:
        if not item.title or not item.source_url:
            raise ValueError("Verified opportunity requires title and source_url")

        source = db.scalar(select(OpportunitySource).where(OpportunitySource.name == item.source_name))
        if not source:
            source = OpportunitySource(
                name=item.source_name,
                source_type=item.source_type,
                base_url=item.base_url,
                is_official=True,
                access_policy="api_or_allowed_fetch",
            )
            db.add(source)
            db.flush()

        category = db.scalar(select(OpportunityCategory).where(OpportunityCategory.slug == item.category_slug))
        if not category:
            category = OpportunityCategory(slug=item.category_slug, name=item.category_slug.replace("_", " ").title())
            db.add(category)
            db.flush()

        state = None
        if item.state:
            state = db.scalar(select(State).where(State.name == item.state))
            if not state:
                state = State(name=item.state)
                db.add(state)
                db.flush()

        content_hash = hashlib.sha256((item.source_url + item.normalized_text).encode("utf-8")).hexdigest()
        snapshot = SourceSnapshot(
            source_id=source.id,
            url=item.source_url,
            raw_json=item.raw,
            raw_text=item.normalized_text,
            content_hash=content_hash,
        )
        db.add(snapshot)

        existing = db.scalar(select(Opportunity).where(Opportunity.source_id == source.id, Opportunity.source_url == item.source_url))
        if not existing:
            existing = Opportunity(
                source_id=source.id,
                category_id=category.id,
                state_id=state.id if state else None,
                title=item.title,
                description=item.description,
                source_url=item.source_url,
                normalized_text=item.normalized_text,
                last_verified_at=datetime.now(timezone.utc),
            )
            db.add(existing)

        existing.category_id = category.id
        existing.state_id = state.id if state else None
        existing.title = item.title
        existing.description = item.description
        existing.provider_name = item.provider_name
        existing.eligibility_text = item.eligibility_text
        existing.income_limit = item.income_limit
        existing.benefits = item.benefits
        existing.official_apply_url = item.official_apply_url
        existing.official_website_url = item.official_website_url
        existing.deadline = item.deadline
        existing.location = item.location
        existing.salary = item.salary
        existing.qualification = item.qualification
        existing.experience = item.experience
        existing.normalized_text = item.normalized_text
        # A verified historical record is useful for provenance, but must never
        # be returned as an active recommendation after its known deadline.
        is_expired = item.deadline is not None and item.deadline < datetime.now(timezone.utc)
        existing.status = "expired" if is_expired else item.status
        existing.verified = item.verified
        existing.manually_verified = item.manually_verified
        existing.verification_method = item.verification_method
        existing.last_verified_at = item.last_verified_at or datetime.now(timezone.utc)
        db.flush()

        db.query(RequiredDocument).filter(RequiredDocument.opportunity_id == existing.id).delete()
        for document_name in dict.fromkeys(name.strip() for name in item.documents if name.strip()):
            db.add(RequiredDocument(opportunity_id=existing.id, name=document_name))

        db.query(EligibilityRule).filter(EligibilityRule.opportunity_id == existing.id).delete()
        if item.eligibility_text:
            db.add(EligibilityRule(opportunity_id=existing.id, rule_type="text", value=item.eligibility_text))
        if item.income_limit:
            db.add(EligibilityRule(opportunity_id=existing.id, rule_type="income_limit", value=item.income_limit))

        db.query(OpportunityTag).filter(OpportunityTag.opportunity_id == existing.id).delete()
        for tag_name in dict.fromkeys(name.strip().lower() for name in item.tags if name.strip()):
            tag = db.scalar(select(Tag).where(Tag.name == tag_name))
            if not tag:
                tag = Tag(name=tag_name)
                db.add(tag)
                db.flush()
            db.add(OpportunityTag(opportunity_id=existing.id, tag_id=tag.id))

        source.last_ingested_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(existing)
        return existing
