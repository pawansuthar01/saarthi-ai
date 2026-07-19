# Saarthi AI Server

FastAPI service for Saarthi AI. It manages authentication, user profiles, conversation state, verified opportunities, source ingestion, ranking, and AI provider failover.

## Local Run

```powershell
cd server
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The client uses `VITE_API_URL=http://localhost:8000`.

## Data Policy

Recommendations are created only from verified PostgreSQL records. Every opportunity stores its source URL, official application URL, and verification timestamp. Ingestion fails closed when a source is not approved or configured.

## AI Providers

Provider order is configured in `.env`:

1. AWS Bedrock Mantle
2. Google Gemini
3. OpenRouter
4. HuggingFace

Provider credentials are environment variables only. The planner and response generator use `ProviderManager`; they do not call provider APIs directly.


