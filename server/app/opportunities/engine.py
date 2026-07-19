from datetime import datetime, timezone
import asyncio
import concurrent.futures

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import Opportunity, OpportunityCategory, RequiredDocument, User
from app.opportunities.ranking import ranking_engine


def run_async(coro):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()
    else:
        return asyncio.run(coro)


class OpportunityEngine:
    def search(
        self,
        db: Session,
        query: str,
        context: dict,
        limit: int = 10,
        offset: int = 0,
        filters: dict | None = None,
        user: User | None = None,
    ) -> list[dict]:
        import logging
        logger = logging.getLogger(__name__)

        filters = filters or {}
        terms = [term for term in query.lower().replace(",", " ").split() if len(term) > 2]
        stmt = select(Opportunity).where(
            Opportunity.status == "active",
            or_(Opportunity.deadline.is_(None), Opportunity.deadline >= datetime.now(timezone.utc)),
            Opportunity.verified.is_(True),
        )
        categories = filters.get("categories") or ([] if not filters.get("category") else [filters["category"]])
        if categories:
            stmt = stmt.where(Opportunity.category.has(OpportunityCategory.slug.in_(categories)))
        location = filters.get("location")
        if location:
            stmt = stmt.where(Opportunity.location.ilike(f"%{location}%"))
        if filters.get("remote_only"):
            stmt = stmt.where(
                or_(
                    Opportunity.location.ilike("%remote%"),
                    Opportunity.normalized_text.ilike("%remote%"),
                    Opportunity.normalized_text.ilike("%work from home%"),
                )
            )
        if terms:
            filters_list = []
            for term in terms[:10]:
                like = f"%{term}%"
                filters_list.extend(
                    [
                        Opportunity.title.ilike(like),
                        Opportunity.description.ilike(like),
                        Opportunity.eligibility_text.ilike(like),
                        Opportunity.normalized_text.ilike(like),
                    ]
                )
            stmt = stmt.where(or_(*filters_list))

        rows = db.scalars(stmt.order_by(Opportunity.last_verified_at.desc()).limit(max((limit + offset) * 3, limit))).all()
        scored = []
        seen = set()
        for row in rows:
            key = (row.source_url or row.title).lower()
            if key in seen:
                continue
            seen.add(key)
            ranking = ranking_engine.score(row, context)
            documents = db.scalars(select(RequiredDocument).where(RequiredDocument.opportunity_id == row.id)).all()
            scored.append(
                {
                    "id": str(row.id),
                    "title": row.title,
                    "description": row.description,
                    "eligibility": row.eligibility_text,
                    "apply_url": row.official_apply_url,
                    "source_url": row.source_url,
                    "source_name": row.source.name if row.source else "",
                    "last_verified_at": row.last_verified_at.isoformat() if row.last_verified_at else "",
                    "required_documents": [document.name for document in documents],
                    "cta": self._cta_for_category(row.category.slug if row.category else ""),
                    "ranking": ranking,
                    "trust_level": "Verified Source",
                }
            )

        # Fallback diagnostics initialization
        database_results_count = len(scored)
        web_search_attempted = False
        web_results_count = 0
        pages_fetched_count = 0
        validated_results_count = 0
        failed_sources = []

        # Trigger fallback only if we don't have enough database results
        if len(scored) < limit:
            web_search_attempted = True
            
            search_query = query
            cat_label = categories[0] if categories else ""
            
            if cat_label in {"govt_job", "private_job", "job"}:
                search_query += " job postings open positions"
            elif cat_label == "hackathon":
                search_query += " hackathon register"
            elif cat_label == "scholarship":
                search_query += " scholarship apply"
            elif cat_label in {"scheme", "government_scheme"}:
                search_query += " scheme portal"

            from app.tools.web_search import web_search, WebSearchInput
            from app.tools.base import ToolContext
            
            web_payload = WebSearchInput(query=search_query, limit=8)
            fake_context = ToolContext(
                user_id=str(user.id) if user else "anonymous",
                chat_id="fallback",
                context=context
            )
            
            try:
                search_res = web_search(db, user or User(), web_payload, fake_context)
                web_items = search_res.get("results") or []
            except Exception as exc:
                web_items = []
                failed_sources.append(f"web_search_api: {str(exc)}")

            if web_items:
                from app.ai.provider_manager import ai_provider_manager
                import json
                
                web_items_for_prompt = [
                    {"title": item["title"], "url": item["url"], "snippet": item["snippet"]}
                    for item in web_items
                ]
                
                discovery_prompt = f"""
                Analyze the following web search results for the query '{query}' in category '{cat_label}'.
                Your task is to identify and extract a list of up to 4 specific, individual opportunity posting/application URLs (NOT generic career portal homepages, directories, listing sites, search result pages, or generic portals).
                
                [Search Results]
                {json.dumps(web_items_for_prompt, indent=2)}
                
                [Guidelines]
                1. Look for specific URLs that direct to a single, distinct job posting, hackathon registration page, or scholarship application.
                2. Filter out search directories or aggregator index pages (e.g., linkedin.com/jobs/search, indeed.com/jobs?q=, naukri.com/jobs).
                3. Return a JSON object matching the schema. Only list URLs that you are highly confident represent an individual posting.
                
                Return JSON matching the schema:
                {{
                    "discovered_urls": [
                        {{
                            "url": "str (the exact URL)",
                            "title": "str (title of the opportunity)",
                            "organization": "str or null (hiring company or organizer)",
                            "is_individual_posting": true
                        }}
                    ]
                }}
                """
                
                try:
                    discovery_res = run_async(ai_provider_manager.generate_json(discovery_prompt, purpose="opportunity_discoverer", timeout_seconds=15))
                    discovered_items = discovery_res.data.get("discovered_urls") or []
                except Exception as exc:
                    discovered_items = []
                    failed_sources.append(f"llm_discovery: {str(exc)}")
                
                discovered_items = [d for d in discovered_items if d.get("is_individual_posting")]
                
                from app.opportunities.validation import validate_job_posting
                
                for candidate in discovered_items[:3]:
                    web_results_count += 1
                    candidate_url = candidate["url"]
                    
                    page_text = ""
                    page_fetched = False
                    if pages_fetched_count < 2:
                        from app.tools.fetch_webpage import fetch_webpage, FetchWebpageInput
                        try:
                            fetch_res = fetch_webpage(db, user or User(), FetchWebpageInput(url=candidate_url), fake_context)
                            if fetch_res.get("status_code") == 200:
                                page_text = fetch_res.get("content") or ""
                                page_fetched = True
                                pages_fetched_count += 1
                        except Exception as exc:
                            failed_sources.append(f"fetch_url({candidate_url[:30]}): {str(exc)}")
                    
                    prompt = f"""
                    Extract structured opportunity details from the following raw web text.
                    
                    [Source Text]
                    Title: {candidate.get('title')}
                    URL: {candidate_url}
                    Content: {page_text[:7000] if page_fetched else "Snippet: " + candidate.get('title')}
                    
                    [Guidelines]
                    1. Evaluate if this page represents a specific, open individual opportunity (e.g. a specific job posting like 'Full Stack Developer at Stripe').
                       - Set "is_individual_posting" to true ONLY if it represents a single specific opening/posting.
                       - Set "is_individual_posting" to false if it is a list of jobs, index page, search result page, or career portal homepage.
                    2. Trust level evaluation:
                       - Set to "Verified Source" only if the source URL is an official page (e.g. official company career page, official government portal .gov, .edu, official organizer site).
                       - Set to "Live Web Result" if it's a reliable third-party page (e.g. LinkedIn, Indeed, Devpost).
                       - Set to "Source not independently verified" if the source page looks unconfirmed, generic, or the information cannot be validated.
                    3. Category must be one of: job, internship, scholarship, scheme, hackathon, fellowship, grant, skill_program.
                    4. Never fabricate or invent missing fields. If a field is not mentioned, set it to null.
                    5. Set official_source_url to the source page URL.
                    6. Set official_apply_url to the direct application page/button link if found, otherwise null or the source URL.
                    
                    Return JSON matching the schema:
                    {{
                        "title": "str (non-empty, exactly from content)",
                        "organization": "str (employer or organizer, non-empty)",
                        "description": "str or null (summary of description)",
                        "location": "str or null (job location)",
                        "category": "str or null",
                        "eligibility": "str or null (requirements)",
                        "required_skills": "list of str or null",
                        "required_documents": "list of str or null",
                        "experience_requirements": "str or null",
                        "salary_or_benefits": "str or null",
                        "posted_date": "str or null",
                        "deadline": "str or null",
                        "official_source_url": "str or null",
                        "official_apply_url": "str or null",
                        "is_individual_posting": "bool (strictly false if index page or list or career portal)",
                        "trust_level": "str (must be one of 'Verified Source', 'Live Web Result', 'Source not independently verified')"
                    }}
                    """
                    
                    try:
                        extraction = run_async(ai_provider_manager.generate_json(prompt, purpose="opportunity_extractor", timeout_seconds=15))
                        extracted = extraction.data
                    except Exception as exc:
                        extracted = None
                        failed_sources.append(f"llm_extraction({candidate_url[:30]}): {str(exc)}")
                    
                    if extracted:
                        is_valid = validate_job_posting(extracted)
                        if is_valid:
                            validated_results_count += 1
                            
                            deadline_dt = None
                            if extracted.get("deadline"):
                                try:
                                    deadline_clean = str(extracted["deadline"]).replace("Z", "+00:00")
                                    deadline_dt = datetime.fromisoformat(deadline_clean)
                                except Exception:
                                    pass
                            
                            dummy_opp = Opportunity(
                                title=extracted["title"],
                                description=extracted.get("description") or "",
                                eligibility_text=extracted.get("eligibility") or "",
                                normalized_text=f"{extracted['title']} {extracted.get('description') or ''} {extracted.get('eligibility') or ''} {extracted.get('location') or ''}".lower(),
                                deadline=deadline_dt,
                                official_apply_url=extracted.get("official_apply_url") or candidate_url,
                                source_url=extracted.get("official_source_url") or candidate_url,
                                verified=True if extracted.get("trust_level") == "Verified Source" else False
                            )
                            
                            ranking = ranking_engine.score(dummy_opp, context)
                            
                            scored.append(
                                {
                                    "id": f"web_{validated_results_count}",
                                    "title": extracted["title"],
                                    "description": extracted.get("description") or candidate.get("title") or "",
                                    "eligibility": extracted.get("eligibility") or "",
                                    "apply_url": extracted.get("official_apply_url") or candidate_url,
                                    "source_url": extracted.get("official_source_url") or candidate_url,
                                    "source_name": extracted.get("organization") or candidate.get("organization") or "",
                                    "last_verified_at": extracted.get("posted_date") or "",
                                    "required_documents": extracted.get("required_documents") or [],
                                    "cta": self._cta_for_category(extracted.get("category") or cat_label or ""),
                                    "ranking": ranking,
                                    "trust_level": extracted.get("trust_level") or "Live Web Result",
                                    "location": extracted.get("location"),
                                    "salary": extracted.get("salary_or_benefits"),
                                    "skills": extracted.get("required_skills"),
                                    "experience": extracted.get("experience_requirements"),
                                    "deadline": extracted.get("deadline")
                                }
                            )

        # Log diagnostics
        logger.info(
            "Search diagnostics: database_results_count=%d, web_search_attempted=%s, web_results_count=%d, pages_fetched_count=%d, validated_results_count=%d, failed_sources=%s",
            database_results_count,
            str(web_search_attempted).lower(),
            web_results_count,
            pages_fetched_count,
            validated_results_count,
            str(failed_sources),
        )

        ranked = sorted(scored, key=lambda item: item["ranking"]["score"], reverse=True)
        return ranked[offset : offset + limit]

    def _cta_for_category(self, category: str) -> str:
        if category in {"scheme", "scholarship"}:
            return "View official portal"
        if category in {"govt_job", "private_job"}:
            return "Apply now"
        if category == "hackathon":
            return "Register"
        return "View details"


opportunity_engine = OpportunityEngine()
