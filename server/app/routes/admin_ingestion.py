from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import IngestionRun, User
from app.db.session import get_db
from app.routes.deps import get_current_user
from app.services.context_keywords import context_keyword_extractor
from app.services.ingestion import INGESTORS


router = APIRouter(prefix="/admin/ingest", tags=["admin-ingestion"])


def run_all_ingestors(db: Session, user: User) -> list[dict]:
    results = []
    for key, ingestor_cls in INGESTORS.items():
        if key == "myscheme":
            keywords = context_keyword_extractor.build_for_user(db, user)
            run = ingestor_cls(keyword=",".join(keywords)).run(db)
        else:
            keywords = []
            run = ingestor_cls().run(db)
        results.append(
            {
                "sourceKey": key,
                "source": run.source_name,
                "status": run.status,
                "keywords": keywords,
                "errorLog": run.error_log,
            }
        )
    return results


@router.post("/all")
def ingest_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    return run_all_ingestors(db, user)


@router.post("")
def ingest_all_root(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    return run_all_ingestors(db, user)


@router.get("/status")
def ingest_status(_: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    runs = db.scalars(select(IngestionRun).order_by(desc(IngestionRun.created_at)).limit(30)).all()
    return [
        {
            "id": str(run.id),
            "source": run.source_name,
            "status": run.status,
            "fetchedCount": run.fetched_count,
            "savedCount": run.saved_count,
            "errorCount": run.error_count,
            "errorLog": run.error_log,
            "createdAt": run.created_at.isoformat() if run.created_at else "",
        }
        for run in runs
    ]


@router.post("/{source}")
def ingest_source(
    source: str,
    keyword: str | None = None,
    size: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    ingestor_cls = INGESTORS.get(source)
    if not ingestor_cls:
        raise HTTPException(status_code=404, detail="Unknown ingestion source")
    if source == "myscheme":
        keywords = [keyword] if keyword else context_keyword_extractor.build_for_user(db, user)
        run = ingestor_cls(keyword=",".join(keywords), size=size).run(db)
    else:
        keywords = []
        run = ingestor_cls().run(db)
    return {
        "id": str(run.id),
        "source": run.source_name,
        "status": run.status,
        "keywords": keywords,
        "fetchedCount": run.fetched_count,
        "savedCount": run.saved_count,
        "errorCount": run.error_count,
        "errorLog": run.error_log,
    }
