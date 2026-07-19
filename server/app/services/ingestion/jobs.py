from app.services.ingestion.base import BaseIngestor, NormalizedOpportunity, SourceUnavailableError


class JobIngestor(BaseIngestor):
    source_name = "National Career Service"
    source_type = "government_job"
    base_url = "https://www.ncs.gov.in"
    category_slug = "govt_job"

    def fetch(self) -> list[dict]:
        raise SourceUnavailableError(
            "Job ingestion requires an approved NCS feed, API, or trusted-source adapter. No records were written."
        )

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        return NormalizedOpportunity(
            title=item.get("job_title") or item.get("title") or "",
            description=item.get("description") or "",
            category_slug=item.get("category_slug") or self.category_slug,
            source_name=item.get("source_name") or self.source_name,
            source_type=item.get("source_type") or self.source_type,
            base_url=item.get("base_url") or self.base_url,
            source_url=item.get("source_url") or "",
            official_apply_url=item.get("apply_link") or "",
            provider_name=item.get("company") or item.get("department") or "",
            qualification=item.get("qualification") or "",
            experience=item.get("experience") or "",
            location=item.get("location") or "",
            salary=item.get("salary") or "",
            raw=item,
        )
