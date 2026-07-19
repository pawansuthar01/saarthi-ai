import re

def validate_job_posting(data: dict) -> bool:
    """
    Validates if the extracted opportunity dictionary represents a specific individual job posting.
    Returns True if valid, False if it is a generic page, search page, careers portal, or invalid.
    """
    if not data:
        return False

    title = str(data.get("title") or "").strip()
    org = str(data.get("organization") or "").strip()
    desc = str(data.get("description") or "").strip()
    url = str(data.get("official_source_url") or data.get("official_apply_url") or "").strip()

    # 1. Core fields check (title, company/organization, and apply path/url must be present)
    if not title or not org or not url:
        return False

    # 2. Check if the LLM flagged it as not an individual posting
    if data.get("is_individual_posting") is False:
        return False

    # 3. Check for aggregator, search engine, or career portal indicators in title, company, or URL
    title_lower = title.lower()
    org_lower = org.lower()
    url_lower = url.lower()

    # Indicators that signify search pages, directories, or career portals rather than specific jobs
    generic_indicators = [
        "1,000+", "jobs", "vacancies", "careers", "search results",
        "top jobs", "best jobs", "hiring now", "job opportunities",
        "openings", "join our team", "career portal", "job listing"
    ]

    # Specific check for search results pages or career list portals
    if "careers" in org_lower and title_lower in {"careers", "career portal", "working at " + org_lower}:
        return False

    # If the title is generic (e.g. "Greenhouse Careers", "Indeed Jobs")
    if any(indicator in title_lower for indicator in ["search results", "workday careers", "greenhouse careers", "indeed jobs", "naukri jobs"]):
        return False

    # Filter out common job aggregators or search pages if they slip in as the title
    if any(domain in url_lower for domain in ["linkedin.com/jobs/search", "indeed.com/q-", "naukri.com/code", "glassdoor.com/job-search"]):
        return False

    # 4. Check for minimum description length to ensure there is actually a job description
    if len(desc) < 20:
        return False

    return True
