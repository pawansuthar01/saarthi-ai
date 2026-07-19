"""Source metadata only. Adding a source never changes agent planning or ranking code."""

from dataclasses import asdict, dataclass
from typing import Literal


IntegrationMethod = Literal[
    "official_api",
    "official_dataset",
    "official_feed",
    "official_website_adapter",
    "manual_import",
    "not_supported",
]


@dataclass(frozen=True)
class SourceSpec:
    key: str
    name: str
    base_url: str
    category: str
    method: IntegrationMethod
    authentication: str
    response_format: str
    refresh_hours: int | None
    verification: str
    fallback: str
    notes: str = ""

    def public(self) -> dict:
        return asdict(self)


# A source only becomes eligible for ingestion after its declared method is configured.
# No adapter may use an undocumented endpoint, browser DevTools endpoint, or bypass login.
SOURCE_CATALOG: tuple[SourceSpec, ...] = (
    SourceSpec("myscheme", "myScheme", "https://www.myscheme.gov.in", "scheme", "manual_import", "Written automation authorization required", "CSV/JSON verified export", 24, "Official URL + source snapshot", "Manual verified import", "Public terms prohibit bots/scrapers without express authorization."),
    SourceSpec("myscheme_rules", "myScheme Rules", "https://rules.myscheme.gov.in", "scheme", "manual_import", "None", "PDF/HTML reviewed export", 168, "Official rule URL + reviewer", "Manual verified import"),
    SourceSpec("data_gov", "Open Government Data India", "https://api.data.gov.in", "scheme", "official_api", "API key per dataset", "JSON/CSV/XML by resource", 24, "Dataset resource id + publisher + timestamp", "Official dataset download"),
    SourceSpec("apisetu", "API Setu", "https://www.apisetu.gov.in", "scheme", "official_api", "Publisher-defined credentials", "Publisher-defined JSON/XML", 24, "API catalog + source snapshot", "Manual verified import", "Only documented APIs approved for this application."),
    SourceSpec("nsp", "National Scholarship Portal", "https://scholarships.gov.in", "scholarship", "manual_import", "Portal/export access as published", "Verified CSV/JSON", 24, "Official application URL + reviewer", "Admin import"),
    SourceSpec("aicte", "AICTE", "https://www.aicte-india.org", "scholarship", "manual_import", "Portal/export access as published", "Verified CSV/JSON", 24, "Official notice URL + reviewer", "Admin import"),
    SourceSpec("ugc", "UGC", "https://www.ugc.gov.in", "scholarship", "manual_import", "Portal/export access as published", "Verified CSV/JSON", 24, "Official notice URL + reviewer", "Admin import"),
    SourceSpec("ncs", "National Career Service", "https://www.ncs.gov.in", "govt_job", "manual_import", "Documented feed/API access required", "Verified CSV/JSON", 12, "Official job URL + expiry check", "Admin import"),
    SourceSpec("upsc", "UPSC", "https://upsc.gov.in", "govt_job", "manual_import", "Official notice export", "PDF/CSV reviewed import", 12, "Official notification + deadline", "Admin import"),
    SourceSpec("ssc", "Staff Selection Commission", "https://ssc.gov.in", "govt_job", "manual_import", "Official notice export", "PDF/CSV reviewed import", 12, "Official notification + deadline", "Admin import"),
    SourceSpec("ibps", "IBPS", "https://www.ibps.in", "govt_job", "manual_import", "Official notice export", "PDF/CSV reviewed import", 12, "Official notification + deadline", "Admin import"),
    SourceSpec("linkedin", "LinkedIn Jobs", "https://www.linkedin.com/jobs", "private_job", "not_supported", "Vetted partner agreement", "Partner-defined", None, "Partner contractual approval", "Employer career sites", "No scraping; Job Posting API is vetted and not a general job-search feed."),
    SourceSpec("indeed", "Indeed", "https://in.indeed.com", "private_job", "manual_import", "Approved Indeed partner credentials", "Partner-defined", 12, "Partner terms + official apply URL", "Employer career sites"),
    SourceSpec("naukri", "Naukri", "https://www.naukri.com", "private_job", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Approved partner source", "Employer career sites"),
    SourceSpec("foundit", "foundit", "https://www.foundit.in", "private_job", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Approved partner source", "Employer career sites"),
    SourceSpec("internshala", "Internshala", "https://internshala.com", "internship", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Approved partner source", "Employer career sites"),
    SourceSpec("wellfound", "Wellfound", "https://wellfound.com/jobs", "private_job", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Approved partner source", "Employer career sites"),
    SourceSpec("devfolio", "Devfolio", "https://devfolio.co/hackathons", "hackathon", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Official registration URL", "Admin import"),
    SourceSpec("unstop", "Unstop", "https://unstop.com", "hackathon", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Official registration URL", "Admin import"),
    SourceSpec("devpost", "Devpost", "https://devpost.com", "hackathon", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Official registration URL", "Admin import"),
    SourceSpec("mlh", "Major League Hacking", "https://mlh.io", "fellowship", "manual_import", "Official export or written approval", "Verified CSV/JSON", 24, "Official program URL", "Admin import"),
    SourceSpec("hack2skill", "Hack2skill", "https://hack2skill.com", "hackathon", "manual_import", "Written API/feed approval", "Partner-defined", 12, "Official registration URL", "Admin import"),
    SourceSpec("gsoc", "Google Summer of Code", "https://summerofcode.withgoogle.com", "fellowship", "manual_import", "Official export or written approval", "Verified CSV/JSON", 24, "Official program URL", "Admin import"),
    SourceSpec("outreachy", "Outreachy", "https://www.outreachy.org", "fellowship", "manual_import", "Official export or written approval", "Verified CSV/JSON", 24, "Official program URL", "Admin import"),
    SourceSpec("startup_india", "Startup India", "https://www.startupindia.gov.in", "grant", "manual_import", "Official export/API access", "Verified CSV/JSON", 24, "Official program URL", "Admin import"),
    SourceSpec("aim", "Atal Innovation Mission", "https://aim.gov.in", "grant", "manual_import", "Official export/API access", "Verified CSV/JSON", 24, "Official program URL", "Admin import"),
    SourceSpec("birac", "BIRAC", "https://birac.nic.in", "grant", "manual_import", "Official export/API access", "Verified CSV/JSON", 24, "Official program URL", "Admin import"),
    SourceSpec("skill_india", "Skill India Digital", "https://www.skillindiadigital.gov.in", "skill_program", "manual_import", "Official export/API access", "Verified CSV/JSON", 24, "Official course URL", "Admin import"),
    SourceSpec("swayam", "SWAYAM", "https://swayam.gov.in", "skill_program", "manual_import", "Official export/API access", "Verified CSV/JSON", 24, "Official course URL", "Admin import"),
    SourceSpec("nptel", "NPTEL", "https://nptel.ac.in", "skill_program", "manual_import", "Official export/API access", "Verified CSV/JSON", 24, "Official course URL", "Admin import"),
)

SOURCE_BY_KEY = {source.key: source for source in SOURCE_CATALOG}
