from app.services.ingestion.base import BaseIngestor, NormalizedOpportunity, SourceUnavailableError


class HackathonIngestor(BaseIngestor):
    source_name = "Devfolio"
    source_type = "hackathon"
    base_url = "https://devfolio.co"
    category_slug = "hackathon"

    def fetch(self) -> list[dict]:
        raise SourceUnavailableError("Hackathon ingestion requires an approved Devfolio or Unstop adapter. No records were written.")

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        return NormalizedOpportunity(
            title=item.get("name") or item.get("title") or "",
            description=item.get("theme") or item.get("description") or "",
            category_slug=self.category_slug,
            source_name=item.get("source_name") or self.source_name,
            source_type=self.source_type,
            base_url=item.get("base_url") or self.base_url,
            source_url=item.get("source_url") or "",
            official_apply_url=item.get("registration_link") or "",
            provider_name=item.get("organizer") or "",
            benefits=item.get("prize") or "",
            raw=item,
        )
