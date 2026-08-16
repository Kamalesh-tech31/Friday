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

    # Gmail configuration
    gmail_enabled: bool = Field(
        default=False,
        description="Enable Gmail service integration"
    )
    gmail_credentials_path: str = Field(
        default="~/.jarvis/gmail_credentials.json",
        description="Path to Gmail OAuth2 user credentials/token cache file"
    )
    gmail_oauth_client_config: str = Field(
        default="~/.jarvis/oauth_client_config.json",
        description="Path to Google OAuth2 client configuration file (client ID/secret)"
    )

    # Phase 5D: Sender Baseline VIP Configuration
    # VIP domains that automatically get HIGH priority
    vip_domains: list[str] = Field(
        default=["citchennai.net", "classroom.google.com"],
        description="Email domains that automatically get HIGH baseline priority"
    )

    # VIP senders (email addresses) by category
    known_professors: list[str] = Field(
        default=[],
        description="Professor email addresses"
    )
    hod_emails: list[str] = Field(
        default=[],
        description="Head of Department email addresses"
    )
    admin_emails: list[str] = Field(
        default=[],
        description="College admin email addresses"
    )
    registrar_emails: list[str] = Field(
        default=[],
        description="Registrar email addresses"
    )
    recruiter_emails: list[str] = Field(
        default=[],
        description="Recruiter email addresses"
    )
    placement_cell_emails: list[str] = Field(
        default=[],
        description="Placement cell contact email addresses"
    )

    # Coding platforms for contest detection
    coding_platforms: dict[str, str] = Field(
        default={
            "codechef.com": "CodeChef",
            "codeforces.com": "Codeforces",
            "leetcode.com": "LeetCode",
            "hackerrank.com": "HackerRank",
        },
        description="Recognized coding platform domains (domain -> display_name)"
    )


@lru_cache
def get_settings() -> Settings:
    """
    Return the application's cached configuration.

    Caching ensures the application uses one consistent
    configuration instance during its lifetime.
    """
    return Settings()