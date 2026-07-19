from typing import Any

import httpx

from app.core.config import get_settings
from app.services.ingestion.base import BaseIngestor, NormalizedOpportunity, SourceUnavailableError


class GovernmentSchemeIngestor(BaseIngestor):
    source_name = "myScheme"
    source_type = "government_scheme"
    base_url = "https://www.myscheme.gov.in"
    category_slug = "scheme"

    def __init__(self, keyword: str | None = None, size: int | None = None) -> None:
        settings = get_settings()
        self.settings = settings
        keyword_source = keyword if keyword is not None else settings.myscheme_default_keywords
        self.keywords = [item.strip() for item in keyword_source.split(",") if item.strip()]
        self.size = max(1, min(size or settings.myscheme_default_size, 100))

    def fetch(self) -> list[dict]:
        # myScheme terms prohibit automated access unless it is expressly authorized.
        if not self.settings.myscheme_automation_authorized:
            raise SourceUnavailableError(
                "myScheme automation requires written authorization. Use a verified export/manual import until MYSCHEME_AUTOMATION_AUTHORIZED=true is approved."
            )
        if not self.settings.myscheme_api_key:
            raise SourceUnavailableError("myScheme ingestion requires MYSCHEME_API_KEY. No records were written.")
        if not self.keywords:
            raise SourceUnavailableError("myScheme ingestion requires profile/chat-derived keywords or an explicit keyword.")

        records: dict[str, dict] = {}
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://www.myscheme.gov.in",
            "User-Agent": "Mozilla/5.0",
            "x-api-key": self.settings.myscheme_api_key,
        }

        with httpx.Client(timeout=30, headers=headers) as client:
            for keyword in self.keywords:
                search_payload = self._search(client, keyword)
                for item in self._extract_records(search_payload):
                    slug = self._pick(item, "slug", "schemeSlug", "scheme_slug")
                    detail = self._detail(client, slug) if slug else {}
                    merged = {"search": item, "detail": detail, "keyword": keyword}
                    key = slug or self._pick(item, "schemeName", "scheme_name", "title", "name") or repr(item)
                    records[key] = merged

        return list(records.values())

    def _search(self, client: httpx.Client, keyword: str) -> dict:
        url = f"{self.settings.myscheme_api_base_url.rstrip('/')}/search/v6/schemes"
        response = client.get(
            url,
            params={"lang": "en", "q": "[]", "keyword": keyword, "sort": "", "from": 0, "size": self.size},
        )
        response.raise_for_status()
        return response.json()

    def _detail(self, client: httpx.Client, slug: str) -> dict:
        url = f"{self.settings.myscheme_api_base_url.rstrip('/')}/schemes/v6/public/schemes"
        response = client.get(url, params={"slug": slug, "lang": "en"})
        response.raise_for_status()
        return response.json()

    def normalize(self, item: dict) -> NormalizedOpportunity | None:
        search = item.get("search") or {}
        detail = item.get("detail") or {}
        record = self._preferred_record(detail) or detail or search

        slug = self._pick(search, "slug", "schemeSlug", "scheme_slug") or self._pick(record, "slug", "schemeSlug", "scheme_slug")
        title = self._text(
            self._pick(record, "schemeName", "scheme_name", "title", "name")
            or self._pick(search, "schemeName", "scheme_name", "title", "name")
        )
        if not title:
            return None

        description = self._text(
            self._pick(record, "briefDescription", "description", "summary", "schemeShortTitle")
            or self._pick(search, "briefDescription", "description", "summary", "schemeShortTitle")
        )
        eligibility = self._text(self._pick(record, "eligibilityCriteria", "eligibility", "eligibilityText"))
        benefits = self._text(self._pick(record, "benefits", "benefit", "schemeBenefits"))
        documents = self._list_text(self._pick(record, "documentsRequired", "requiredDocuments", "documents"))
        tags = self._list_text(self._pick(record, "tags", "schemeCategory", "category", "beneficiaryType"))
        state = self._text(self._pick(record, "beneficiaryState", "state", "stateName"))
        apply_url = self._text(self._pick(record, "applicationUrl", "applyUrl", "apply_url", "officialApplyUrl"))

        source_url = f"{self.base_url}/schemes/{slug}" if slug else self._text(self._pick(record, "sourceUrl", "url"))

        return NormalizedOpportunity(
            title=title,
            description=description or title,
            category_slug=self.category_slug,
            source_name=self.source_name,
            source_type=self.source_type,
            base_url=self.base_url,
            source_url=source_url,
            official_apply_url=apply_url,
            official_website_url=source_url,
            provider_name=self._text(self._pick(record, "nodalMinistryName", "ministry", "department")),
            eligibility_text=eligibility,
            income_limit=self._text(self._pick(record, "incomeLimit", "income_limit")),
            benefits=benefits,
            state=state or None,
            documents=documents,
            tags=tags + [item.get("keyword", "")],
            raw=item,
        )

    def _preferred_record(self, payload: Any) -> dict | None:
        if isinstance(payload, dict):
            for key in ("data", "scheme", "result"):
                value = payload.get(key)
                if isinstance(value, dict):
                    return value
            return payload
        return None

    def _extract_records(self, payload: Any) -> list[dict]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if not isinstance(payload, dict):
            return []

        candidate_keys = ("data", "schemes", "results", "hits", "items", "content")
        for key in candidate_keys:
            value = payload.get(key)
            if isinstance(value, list):
                rows = [item for item in value if isinstance(item, dict)]
                if rows:
                    return rows
            if isinstance(value, dict):
                rows = self._extract_records(value)
                if rows:
                    return rows

        for value in payload.values():
            rows = self._extract_records(value)
            if rows:
                return rows
        return []

    def _pick(self, data: dict, *keys: str) -> Any:
        for key in keys:
            if key in data and data[key] not in (None, ""):
                return data[key]
        for value in data.values():
            if isinstance(value, dict):
                found = self._pick(value, *keys)
                if found not in (None, ""):
                    return found
        return None

    def _text(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        if isinstance(value, list):
            return "\n".join(self._text(item) for item in value if self._text(item)).strip()
        if isinstance(value, dict):
            if "label" in value or "value" in value:
                return " ".join(self._text(value.get(key)) for key in ("label", "value") if value.get(key)).strip()
            return "\n".join(f"{key}: {self._text(item)}" for key, item in value.items() if self._text(item)).strip()
        return str(value).strip()

    def _list_text(self, value: Any) -> list[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [self._text(item) for item in value if self._text(item)]
        text = self._text(value)
        return [text] if text else []
