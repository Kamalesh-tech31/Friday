from functools import lru_cache
import os
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def ensure_migrated_friday_home() -> None:
    """Raise a clear error if legacy ~/.jarvis/ exists without ~/.friday/."""
    legacy_dir = Path("~/.jarvis").expanduser()
    new_dir = Path("~/.friday").expanduser()
    if legacy_dir.exists() and not new_dir.exists():
        raise FileNotFoundError(
            f"Legacy directory '{legacy_dir}' (~/.jarvis/) exists, "
            f"but '{new_dir}' (~/.friday/) does not. "
            f"Move '{legacy_dir}' to '{new_dir}' (and re-consent Gmail OAuth in read-only mode)."
        )


class Settings(BaseSettings):
    """
    Central configuration for Friday.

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
    friday_env: str = Field(default="development")
    local_timezone: str = Field(
        default="Asia/Kolkata",
        description="IANA timezone name used to interpret naive deadline times parsed from email bodies",
    )

    @field_validator("local_timezone")
    @classmethod
    def _validate_local_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"Invalid IANA timezone: {value!r}") from exc
        return value

    # LLM
    llm_api_key: str = Field(default="")

    # Gmail configuration
    gmail_enabled: bool = Field(
        default=False,
        description="Enable Gmail service integration"
    )
    gmail_credentials_path: str = Field(
        default="~/.friday/gmail_credentials.json",
        description="Path to Gmail OAuth2 user credentials/token cache file"
    )
    gmail_oauth_client_config: str = Field(
        default="~/.friday/oauth_client_config.json",
        description="Path to Google OAuth2 client configuration file (client ID/secret)"
    )

    @model_validator(mode="before")
    @classmethod
    def _reject_unmigrated_jarvis_config(cls, data: Any) -> Any:
        raw_keys: dict[str, str] = {}
        if isinstance(data, dict):
            for k in data:
                raw_keys[str(k).upper()] = str(k)
        for k in os.environ:
            raw_keys.setdefault(k.upper(), k)

        for upper_key, orig_key in raw_keys.items():
            if not upper_key.startswith("JARVIS_"):
                continue
            suffix = upper_key[len("JARVIS_"):]
            new_upper = f"FRIDAY_{suffix}"
            field_match = suffix.lower() in cls.model_fields
            has_new = new_upper in raw_keys or (field_match and suffix in raw_keys)
            if not has_new:
                suggested = suffix if (field_match and suffix != "ENV") else new_upper
                raise ValueError(
                    f"Legacy configuration variable '{orig_key}' is set, but '{suggested}' "
                    f"is not. Rename '{orig_key}' to '{suggested}' in .env or your environment."
                )

        try:
            ensure_migrated_friday_home()
        except FileNotFoundError as exc:
            raise ValueError(str(exc)) from exc

        return data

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