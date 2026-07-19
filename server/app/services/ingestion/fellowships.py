from app.services.ingestion.base import BaseIngestor, NormalizedOpportunity, SourceUnavailableError


class FellowshipIngestor(BaseIngestor):
    source_name = "MLH Fellowship"
    source_type = "fellowship"
    base_url = "https://fellowship.mlh.io"
    category_slug = "fellowship"

    def fetch(self) -> list[dict]:
        raise SourceUnavailableError("Fellowship ingestion requires an approved MLH or GSoC adapter. No records were written.")

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        return NormalizedOpportunity(
            title=item.get("name") or item.get("title") or "",
            description=item.get("benefits") or item.get("description") or "",
            category_slug=self.category_slug,
            source_name=item.get("source_name") or self.source_name,
            source_type=self.source_type,
            base_url=item.get("base_url") or self.base_url,
            source_url=item.get("source_url") or "",
            official_apply_url=item.get("apply_link") or "",
            eligibility_text=item.get("eligibility") or "",
            benefits=item.get("benefits") or "",
            raw=item,
        )
