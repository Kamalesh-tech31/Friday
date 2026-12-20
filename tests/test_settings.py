import os
import socket
from pathlib import Path

import pytest
from pydantic import ValidationError

from friday.config.settings import Settings, get_settings


def test_settings_load():
    settings = get_settings()

    assert settings.friday_env == "development"


def test_settings_isolated_from_dotenv_home_and_network(tmp_path, monkeypatch):
    dotenv_dir = tmp_path / "dotenv_dir"
    dotenv_dir.mkdir()
    (dotenv_dir / ".env").write_text(
        "FRIDAY_ENV=should_be_ignored\nGMAIL_ENABLED=true\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(dotenv_dir)

    assert Settings.model_config.get("env_file") is None
    settings = Settings()
    assert settings.friday_env == "development"
    assert settings.gmail_enabled is False

    home = Path.home()
    assert home.is_relative_to(tmp_path)
    assert os.path.expanduser("~") == str(home)
    assert not any(
        k.upper().startswith(("JARVIS_", "FRIDAY_", "GOOGLE_"))
        or k.upper() == "LLM_API_KEY"
        for k in os.environ
    )

    with pytest.raises(RuntimeError, match="Network calls are disabled"):
        socket.create_connection(("example.com", 80), timeout=1)


def test_legacy_jarvis_env_var_raises_clear_migration_error(monkeypatch):
    monkeypatch.setenv("JARVIS_ENV", "development")

    with pytest.raises(ValidationError, match="JARVIS_ENV.*FRIDAY_ENV"):
        Settings()


def test_legacy_jarvis_env_var_allowed_when_friday_env_also_set(monkeypatch):
    monkeypatch.setenv("JARVIS_ENV", "development")
    monkeypatch.setenv("FRIDAY_ENV", "production")

    settings = Settings()
    assert settings.friday_env == "production"


def test_legacy_jarvis_home_dir_raises_clear_migration_error():
    legacy_dir = Path.home() / ".jarvis"
    legacy_dir.mkdir(parents=True, exist_ok=True)

    with pytest.raises(ValidationError, match=r"\.jarvis.*\.friday"):
        Settings()


def test_legacy_jarvis_home_dir_allowed_when_friday_dir_exists():
    (Path.home() / ".jarvis").mkdir(parents=True, exist_ok=True)
    (Path.home() / ".friday").mkdir(parents=True, exist_ok=True)

    settings = Settings()
    assert settings.friday_env == "development"


def test_local_timezone_default_and_validation(monkeypatch):
    assert Settings().local_timezone == "Asia/Kolkata"

    monkeypatch.setenv("LOCAL_TIMEZONE", "America/New_York")
    assert Settings().local_timezone == "America/New_York"

    monkeypatch.setenv("LOCAL_TIMEZONE", "Not/A_Real_Zone")
    with pytest.raises(ValidationError, match="Invalid IANA timezone"):
        Settings()