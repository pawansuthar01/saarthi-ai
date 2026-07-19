from html.parser import HTMLParser
import html
import urllib.parse
from urllib.parse import urlparse
import logging
import re
import xml.etree.ElementTree as ET

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import User
from app.tools.base import ToolContext

logger = logging.getLogger(__name__)


class WebSearchInput(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    queries: list[str] = Field(default_factory=list, max_length=4)
    required_terms: list[str] = Field(default_factory=list, max_length=12)
    limit: int = Field(default=5, ge=1, le=10)
    fallback_if_no_results: bool = False


class WebSearchOutput(BaseModel):
    results: list[dict]
    provider: str = "google_programmable_search"


def _filter_relevant_results(query: str, results: list[dict], required_terms: list[str] | None = None) -> list[dict]:
    """Apply the agent's explicit result-quality contract to public search."""
    stop_words = {"the", "and", "for", "with", "from", "near", "best", "find", "search", "current", "official", "apply", "all", "show", "list", "opportunity", "opportunities"}
    terms = [term for term in re.findall(r"[a-z0-9+#.]{3,}", query.casefold()) if term not in stop_words and not term.startswith("site")]
    if not terms:
        return []
    required = [term.casefold().strip() for term in (required_terms or []) if term.strip()]
    relevant = []
    for result in results:
        haystack = " ".join(str(result.get(key) or "") for key in ("title", "snippet", "url", "source")).casefold()
        if not any(term in haystack for term in terms):
            continue
        if required and not any(term in haystack for term in required):
            continue
        relevant.append(result)
    return relevant


class DDGHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self.current_result = None
        self.in_title = False
        self.in_snippet = False
        self.temp_title = []
        self.temp_snippet = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        cls = attrs_dict.get("class", "")

        if tag == "div" and "result" in cls and "results" not in cls:
            if self.current_result and self.current_result.get("url"):
                self.current_result["title"] = "".join(self.temp_title).strip()
                self.current_result["snippet"] = "".join(self.temp_snippet).strip()
                self.results.append(self.current_result)
            self.current_result = {"title": "", "url": "", "snippet": ""}
            self.temp_title = []
            self.temp_snippet = []
            self.in_title = False
            self.in_snippet = False

        if self.current_result is not None:
            if tag == "a" and "result__a" in cls:
                self.in_title = True
                href = attrs_dict.get("href", "")
                parsed_href = urllib.parse.urlparse(href)
                query_params = urllib.parse.parse_qs(parsed_href.query)
                if "uddg" in query_params:
                    self.current_result["url"] = query_params["uddg"][0]
                else:
                    self.current_result["url"] = href
            elif tag == "a" and "result__snippet" in cls:
                self.in_snippet = True
            elif tag == "div" and "result__snippet" in cls:
                self.in_snippet = True

    def handle_endtag(self, tag):
        if tag == "a" and self.in_title:
            self.in_title = False
        elif (tag == "a" or tag == "div") and self.in_snippet:
            self.in_snippet = False

    def handle_data(self, data):
        if self.current_result is not None:
            if self.in_title:
                self.temp_title.append(data)
            elif self.in_snippet:
                self.temp_snippet.append(data)

    def get_results(self) -> list[dict]:
        if self.current_result and self.current_result.get("url"):
            self.current_result["title"] = "".join(self.temp_title).strip()
            self.current_result["snippet"] = "".join(self.temp_snippet).strip()
            self.results.append(self.current_result)
            self.current_result = None

        seen_urls = set()
        unique_results = []
        for r in self.results:
            url = r["url"]
            if url and url not in seen_urls:
                seen_urls.add(url)
                unique_results.append({
                    "title": r["title"] or urllib.parse.urlparse(url).netloc,
                    "url": url,
                    "snippet": r["snippet"],
                    "source": urllib.parse.urlparse(url).netloc.removeprefix("www."),
                })
        return unique_results


def _duckduckgo_fallback_search(query: str, limit: int) -> dict:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Referer": "https://duckduckgo.com/",
    }
    
    try:
        response = httpx.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers=headers,
            timeout=10,
            follow_redirects=True,
        )
        response.raise_for_status()
        
        parser = DDGHTMLParser()
        parser.feed(response.text)
        results = parser.get_results()[:limit]
        return {"results": results, "provider": "duckduckgo_html"}
    except Exception as exc:
        logger.error(f"DuckDuckGo fallback search failed: {exc}")
        return {"results": [], "provider": "duckduckgo_html"}


def _google_html_fallback_search(query: str, limit: int) -> dict:
    """Secondary public search fallback when DuckDuckGo returns an anti-bot page."""
    try:
        response = httpx.get(
            "https://www.google.com/search",
            params={"q": query, "num": limit},
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"},
            timeout=12,
            follow_redirects=True,
        )
        response.raise_for_status()
        results = []
        seen_urls = set()
        # Google search result links that contain an h3 are stable enough for
        # this no-key fallback. Keep only direct public HTTP(S) destinations.
        for match in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', response.text, re.S):
            url, fragment = html.unescape(match.group(1)), match.group(2)
            title_match = re.search(r'<h3[^>]*>(.*?)</h3>', fragment, re.S)
            if not title_match or url in seen_urls or "google." in urlparse(url).netloc:
                continue
            title = html.unescape(re.sub(r"<[^>]+>", "", title_match.group(1))).strip()
            if not title:
                continue
            seen_urls.add(url)
            results.append({"title": title, "url": url, "snippet": "", "source": urlparse(url).netloc.removeprefix("www.")})
            if len(results) >= limit:
                break
        return {"results": results, "provider": "google_html"}
    except Exception as exc:
        logger.error(f"Google HTML fallback search failed: {exc}")
        return {"results": [], "provider": "google_html"}


def _bing_rss_fallback_search(query: str, limit: int) -> dict:
    """RSS has a stable, structured response when search HTML is blocked."""
    try:
        response = httpx.get(
            "https://www.bing.com/search",
            params={"q": query, "format": "rss"},
            headers={"User-Agent": "SaarthiAI/1.0", "Accept": "application/rss+xml, application/xml, text/xml"},
            timeout=12,
            follow_redirects=True,
        )
        response.raise_for_status()
        root = ET.fromstring(response.text)
        results = []
        for item in root.findall("./channel/item"):
            title = (item.findtext("title") or "").strip()
            url = (item.findtext("link") or "").strip()
            snippet = (item.findtext("description") or "").strip()
            if not title or not url or not url.startswith(("https://", "http://")):
                continue
            results.append({"title": title, "url": url, "snippet": snippet, "source": urlparse(url).netloc.removeprefix("www.")})
            if len(results) >= limit:
                break
        return {"results": results, "provider": "bing_rss"}
    except Exception as exc:
        logger.error(f"Bing RSS fallback search failed: {exc}")
        return {"results": [], "provider": "bing_rss"}


def web_search(_db: Session, _user: User, payload: WebSearchInput, _context: ToolContext) -> dict:
    search_queries = [payload.query, *payload.queries]
    unique_queries = list(dict.fromkeys(query.strip() for query in search_queries if len(query.strip()) >= 2))[:4]
    if len(unique_queries) > 1:
        merged: list[dict] = []
        seen_urls: set[str] = set()
        providers: list[str] = []
        for query in unique_queries:
            result = web_search(_db, _user, WebSearchInput(query=query, limit=payload.limit, required_terms=payload.required_terms), _context)
            providers.append(str(result.get("provider") or "web"))
            for item in result.get("results") or []:
                url = str(item.get("url") or "")
                if url and url not in seen_urls:
                    seen_urls.add(url)
                    merged.append(item)
        return {"results": _filter_relevant_results(" ".join(unique_queries), merged, payload.required_terms)[: payload.limit * len(unique_queries)], "provider": "+".join(dict.fromkeys(providers))}

    settings = get_settings()
    if not settings.google_search_api_key or not settings.google_search_engine_id:
        logger.info("Google Search API key or Search Engine ID not configured. Using DuckDuckGo fallback.")
        fallback = _duckduckgo_fallback_search(payload.query, payload.limit)
        if fallback["results"]:
            fallback["results"] = _filter_relevant_results(payload.query, fallback["results"], payload.required_terms)
            if fallback["results"]:
                return fallback
        google_fallback = _google_html_fallback_search(payload.query, payload.limit)
        if google_fallback["results"]:
            google_fallback["results"] = _filter_relevant_results(payload.query, google_fallback["results"], payload.required_terms)
            if google_fallback["results"]:
                return google_fallback
        bing_fallback = _bing_rss_fallback_search(payload.query, payload.limit)
        bing_fallback["results"] = _filter_relevant_results(payload.query, bing_fallback["results"], payload.required_terms)
        return bing_fallback

    response = httpx.get(
        settings.google_search_base_url,
        params={
            "key": settings.google_search_api_key,
            "cx": settings.google_search_engine_id,
            "q": payload.query,
            "num": payload.limit,
            "safe": "active",
        },
        headers={"Accept": "application/json", "User-Agent": "SaarthiAI/1.0"},
        timeout=10,
        follow_redirects=True,
    )
    response.raise_for_status()
    items = response.json().get("items") or []

    results = []
    for item in items:
        url = str(item.get("link") or "").strip()
        title = str(item.get("title") or "").strip()
        snippet = str(item.get("snippet") or "").strip()
        if not url or not title:
            continue
        results.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet,
                "source": urlparse(url).netloc.removeprefix("www."),
            }
        )
    return {"results": _filter_relevant_results(payload.query, results, payload.required_terms), "provider": "google_programmable_search"}
