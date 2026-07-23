from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.routes import admin, admin_ingestion, auth, chats, opportunities, profile
from app.workers.scheduler import create_scheduler


settings = get_settings()
app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(chats.router)
app.include_router(opportunities.router)
app.include_router(admin_ingestion.router)
app.include_router(admin.router)

_scheduler = create_scheduler()


@app.on_event("startup")
def start_scheduler() -> None:
    if _scheduler and not _scheduler.running:
        _scheduler.start()


@app.on_event("shutdown")
def stop_scheduler() -> None:
    if _scheduler and _scheduler.running:
        _scheduler.shutdown()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
