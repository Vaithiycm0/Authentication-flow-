from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "Auth System API"
    environment: Literal["development", "production", "test"] = "development"
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "auth_db"
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 86400
    cookie_name: str = "session_id"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    login_rate_limit: int = 10
    login_rate_window_seconds: int = 900
    register_rate_limit: int = 10
    register_rate_window_seconds: int = 3600
    trust_proxy_headers: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
