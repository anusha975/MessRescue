from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Mess Rescue API"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173"

    DATABASE_URL: str = "sqlite+aiosqlite:///./mess_rescue_dev.db"

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""

    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_VISION_MODEL: str = "gemini-2.5-flash"
    GEMINI_CHAT_MODEL: str = "gemini-2.5-flash"
    MAX_MENU_UPLOAD_MB: int = 10

    # Swiggy MCP Integration (server-side only)
    SWIGGY_MCP_MODE: str = "auto"
    SWIGGY_MCP_FOOD_URL: str = "https://mcp.swiggy.com/food"
    SWIGGY_MCP_DINEOUT_URL: str = "https://mcp.swiggy.com/dineout"
    SWIGGY_MCP_OAUTH_TOKEN: str = ""

    # Rate Limiting & Observability
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 180
    RATE_LIMIT_SENSITIVE_PER_MINUTE: int = 30

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def supabase_configured(self) -> bool:
        return bool(self.SUPABASE_URL and (self.SUPABASE_ANON_KEY or self.SUPABASE_SERVICE_ROLE_KEY))


@lru_cache
def get_settings() -> Settings:
    return Settings()
