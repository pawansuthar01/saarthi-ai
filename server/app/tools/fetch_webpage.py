from html.parser import HTMLParser
import logging
import re
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import User
from app.tools.base import ToolContext
from app.tools.web_search import WebSearchInput, web_search

logger = logging.getLogger(__name__)


class FetchWebpageInput(BaseModel):
    url: str = Field(description="The exact absolute URL of the webpage to fetch and read.")


class FetchWebpageOutput(BaseModel):
    url: str
    title: str
    content: str
    status_code: int
    dynamic_content: bool = False
    search_results: list[dict] = Field(default_factory=list)


class WebpageTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.recording = True
        self.text_parts = []
        self.title = ""
        self.in_title = False
        self.ignore_tags = {"script", "style", "head", "meta", "link", "noscript", "header", "footer", "nav"}

    def handle_starttag(self, tag, attrs):
        if tag in self.ignore_tags:
            self.recording = False
        if tag == "title":
            self.in_title = True
        
        # Add spacing/newlines for structural elements
        if tag in {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr"}:
            self.text_parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.ignore_tags:
            self.recording = True
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif self.recording:
            cleaned = data.strip()
            if cleaned:
                self.text_parts.append(cleaned + " ")

    def get_text(self) -> str:
        full_text = "".join(self.text_parts)
        # Normalize and clean up excessive whitespace and consecutive newlines
        full_text = re.sub(r'\n\s*\n+', '\n\n', full_text)
        full_text = re.sub(r'[ \t]+', ' ', full_text)
        return full_text.strip()


def _sitemap_fallback(url: str, path_terms: str) -> list[dict]:
    """Discover public, indexable pages when a subdomain is JS-only."""
    host = urlparse(url).netloc.removeprefix("www.")
    labels = host.split(".")
    root_host = ".".join(labels[-2:]) if len(labels) > 2 else host
    try:
        sitemap = httpx.get(f"https://{root_host}/sitemap.xml", headers={"User-Agent": "SaarthiAI/1.0"}, timeout=12, follow_redirects=True)
        if sitemap.status_code >= 400:
            return []
        urls = re.findall(r"<loc>(.*?)</loc>", sitemap.text, flags=re.I)
        keywords = {"course", "cohort", "learn", *path_terms.lower().split()}
        results = []
        for item_url in urls:
            parsed = urlparse(item_url.strip())
            path = parsed.path.strip("/")
            if not path or not any(keyword in path.lower() for keyword in keywords):
                continue
            title = re.sub(r"[-_/]+", " ", path).title()
            results.append({"title": title, "url": item_url.strip(), "snippet": "Official indexed page", "source": root_host})
        return results[:6]
    except Exception as exc:
        logger.info(f"Sitemap fallback failed for {root_host}: {exc}")
        return []


def _reader_mode_fallback(url: str) -> tuple[str, str]:
    """Try reader-mode extraction for pages whose visible content is client-rendered."""
    try:
        response = httpx.get(
            f"https://r.jina.ai/http://{url}",
            headers={"Accept": "text/plain", "User-Agent": "SaarthiAI/1.0"},
            timeout=20,
            follow_redirects=True,
        )
        response.raise_for_status()
        markdown = response.text.strip()
        title_match = re.search(r"^Title:\s*(.+)$", markdown, flags=re.M)
        # Remove the reader metadata before handing content to the model.
        body_match = re.search(r"Markdown Content:\s*(.*)$", markdown, flags=re.S)
        body = body_match.group(1).strip() if body_match else markdown
        return (title_match.group(1).strip() if title_match else "", body)
    except Exception as exc:
        logger.info(f"Reader-mode fallback failed for {url}: {exc}")
        return "", ""


def fetch_webpage(_db: Session, _user: User, payload: FetchWebpageInput, _context: ToolContext) -> dict:
    url = payload.url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    try:
        response = httpx.get(
            url,
            headers=headers,
            timeout=15,
            follow_redirects=True,
        )
        status_code = response.status_code
        if status_code >= 400:
            return {
                "url": url,
                "title": "Error",
                "content": f"Failed to retrieve webpage. HTTP Status Code: {status_code}",
                "status_code": status_code,
            }

        html_content = response.text
        extractor = WebpageTextExtractor()
        extractor.feed(html_content)
        text = extractor.get_text()

        # Truncate content to avoid exceeding LLM context limits (e.g. ~12000 characters)
        max_chars = 12000
        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n[Content truncated due to length limits...]"

        # Many modern learning portals render their catalogue only in the
        # browser.  A sparse static response is not a useful terminal result:
        # search the same public domain for indexable pages and return those
        # real links to the response layer.
        dynamic_content = len(text) < 280
        if dynamic_content:
            reader_title, reader_text = _reader_mode_fallback(str(response.url))
            if len(reader_text) > len(text):
                text = reader_text[:12000]
                if reader_title and not extractor.title.strip():
                    extractor.title = reader_title
                dynamic_content = len(text) < 280
        search_results: list[dict] = []
        if dynamic_content:
            parsed = urlparse(str(response.url))
            path_terms = " ".join(part for part in re.split(r"[^a-zA-Z0-9]+", parsed.path) if part)
            fallback_query = f"site:{parsed.netloc.removeprefix('www.')} {path_terms}".strip()
            fallback = web_search(_db, _user, WebSearchInput(query=fallback_query, limit=6), _context)
            search_results = fallback.get("results") or []
            if not search_results:
                search_results = _sitemap_fallback(str(response.url), path_terms)

        return {
            "url": url,
            "title": extractor.title.strip() or "Untitled Page",
            "content": text,
            "status_code": status_code,
            "dynamic_content": dynamic_content,
            "search_results": search_results,
        }
    except Exception as exc:
        logger.error(f"Failed to fetch webpage at {url}: {exc}")
        return {
            "url": url,
            "title": "Error",
            "content": f"An error occurred while fetching the webpage: {str(exc)}",
            "status_code": 500,
        }
