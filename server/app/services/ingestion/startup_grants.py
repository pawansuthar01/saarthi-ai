from app.services.ingestion.base import BaseIngestor, NormalizedOpportunity, SourceUnavailableError


class StartupGrantIngestor(BaseIngestor):
    source_name = "Startup India"
    source_type = "startup_grant"
    base_url = "https://www.startupindia.gov.in"
    category_slug = "grant"

    def fetch(self) -> list[dict]:
        raise SourceUnavailableError("Startup grant ingestion requires a Startup India API or verified export adapter. No records were written.")

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        return NormalizedOpportunity(
            title=item.get("program_name") or item.get("title") or "",
            description=item.get("description") or item.get("funding") or "",
            category_slug=self.category_slug,
            source_name=self.source_name,
            source_type=self.source_type,
            base_url=self.base_url,
            source_url=item.get("source_url") or "",
            official_apply_url=item.get("apply_link") or "",
            eligibility_text=item.get("eligibility") or "",
            benefits=item.get("funding") or "",
            raw=item,
        )
