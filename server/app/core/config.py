from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


SERVER_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=SERVER_ENV_FILE, env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Saarthi AI Server"
    environment: str = "development"
    api_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    saarthi_app_base_url: str = "http://localhost:5173"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/saarthi_ai"
    jwt_secret: str = Field(default="change-me")
    jwt_expires_minutes: int = 60 * 24 * 30

    otp_expires_minutes: int = 10
    otp_dev_mode: bool = False
    whatsapp_api_base_url: str = "https://wa-api.suthartech.com"
    whatsapp_api_key: str | None = None
    whatsapp_session_id: str | None = None
    whatsapp_sender_name: str = "Saarthi AI"

    myscheme_api_base_url: str = "https://api.myscheme.gov.in"
    myscheme_api_key: str | None = None
    myscheme_default_keywords: str = ""
    myscheme_default_size: int = 10
    myscheme_automation_authorized: bool = False

    google_search_api_key: str | None = None
    google_search_engine_id: str | None = None
    google_search_base_url: str = "https://www.googleapis.com/customsearch/v1"

    ai_provider_primary: str = "bedrock_mantle"
    ai_provider_fallback_1: str | None = "gemini"
    ai_provider_fallback_2: str | None = "openrouter"
    ai_provider_fallback_3: str | None = "huggingface"

    bedrock_mantle_api_base_url: str = "https://bedrock-mantle.ap-south-1.api.aws/v1"
    bedrock_mantle_api_key: str | None = None
    bedrock_mantle_reasoning_models: str = "moonshotai.kimi-k2.5,qwen.qwen3-coder-next,deepseek.v3.2,zai.glm-5"
    bedrock_mantle_vision_model: str = "qwen.qwen3-vl-235b-a22b-instruct"
    bedrock_mantle_coding_model: str = "qwen.qwen3-coder-next"

    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-pro"
    gemini_fallback_model: str = "gemini-2.5-flash"

    openrouter_api_key: str | None = None
    openrouter_model: str | None = None

    groq_api_key: str | None = None
    groq_model: str | None = None

    huggingface_api_key: str | None = None
    huggingface_model: str | None = None

    embedding_provider: str = "gemini"
    embedding_model: str | None = None
    enable_scheduler: bool = False

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]

    @property
    def provider_order(self) -> list[str]:
        providers = [
            self.ai_provider_primary,
            self.ai_provider_fallback_1,
            self.ai_provider_fallback_2,
            self.ai_provider_fallback_3,
        ]
        return [provider for provider in providers if provider]

    @property
    def bedrock_mantle_models(self) -> list[str]:
        return [model.strip() for model in self.bedrock_mantle_reasoning_models.split(",") if model.strip()]

    @property
    def gemini_models(self) -> list[str]:
        return list(dict.fromkeys(model for model in (self.gemini_model, self.gemini_fallback_model) if model))



@lru_cache
def get_settings() -> Settings:
    return Settings()
