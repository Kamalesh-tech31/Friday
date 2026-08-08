from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central configuration for Jarvis.

    Values are loaded from environment variables and .env.
    Secrets must never be hardcoded here.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    jarvis_env: str = Field(default="development")

    # LLM
    llm_api_key: str = Field(default="")

    # Google / Gmail
    google_client_id: str = Field(default="")
    google_client_secret: str = Field(default="")


@lru_cache
def get_settings() -> Settings:
    """
    Return the application's cached configuration.

    Caching ensures the application uses one consistent
    configuration instance during its lifetime.
    """
    return Settings()