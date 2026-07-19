from app.services.ingestion.fellowships import FellowshipIngestor
from app.services.ingestion.government_schemes import GovernmentSchemeIngestor
from app.services.ingestion.hackathons import HackathonIngestor
from app.services.ingestion.jobs import JobIngestor
from app.services.ingestion.scholarships import ScholarshipIngestor
from app.services.ingestion.startup_grants import StartupGrantIngestor


INGESTORS = {
    "myscheme": GovernmentSchemeIngestor,
    "scholarships": ScholarshipIngestor,
    "jobs": JobIngestor,
    "hackathons": HackathonIngestor,
    "fellowships": FellowshipIngestor,
    "startup_grants": StartupGrantIngestor,
}

