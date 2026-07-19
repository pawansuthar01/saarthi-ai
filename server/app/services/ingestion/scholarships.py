from app.services.ingestion.base import BaseIngestor, NormalizedOpportunity, SourceUnavailableError


class ScholarshipIngestor(BaseIngestor):
    source_name = "National Scholarship Portal"
    source_type = "scholarship"
    base_url = "https://scholarships.gov.in"
    category_slug = "scholarship"

    def fetch(self) -> list[dict]:
        raise SourceUnavailableError(
            "Scholarship ingestion requires an official export, API, or configured state portal adapter. No records were written."
        )

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        return NormalizedOpportunity(
            title=item.get("scholarship_name") or item.get("title") or "",
            description=item.get("description") or item.get("eligibility") or "",
            category_slug=self.category_slug,
            source_name=item.get("source_name") or self.source_name,
            source_type=self.source_type,
            base_url=item.get("base_url") or self.base_url,
            source_url=item.get("source_url") or "",
            official_apply_url=item.get("official_link") or item.get("apply_url") or "",
            eligibility_text=item.get("eligibility") or "",
            income_limit=item.get("income_criteria") or "",
            state=item.get("state"),
            raw=item,
        )
