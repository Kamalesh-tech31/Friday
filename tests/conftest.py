from pathlib import Path
import os
import socket
import urllib.request
from typing import Iterator

import pytest

from friday.config.settings import Settings, get_settings

_ENV_PREFIXES = (
    "JARVIS_",
    "FRIDAY_",
    "GOOGLE_",
    "GMAIL_",
    "LLM_",
    "OPENAI_",
    "ANTHROPIC_",
    "GEMINI_",
    "GROQ_",
    "CEREBRAS_",
)
_SENSITIVE_ENV_KEYS = {
    "LLM_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "CEREBRAS_API_KEY",
    "GOOGLE_API_KEY",
}


@pytest.fixture(autouse=True)
def isolate_test_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Isolate every test from .env, user credential dirs, env secrets, and network."""
    isolated_home = tmp_path / "home"
    isolated_home.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("HOME", str(isolated_home))
    monkeypatch.setenv("USERPROFILE", str(isolated_home))
    if os.name == "nt":
        drive, tail = os.path.splitdrive(str(isolated_home))
        monkeypatch.setenv("HOMEDRIVE", drive)
        monkeypatch.setenv("HOMEPATH", tail)

    for key in list(os.environ):
        upper = key.upper()
        if upper.startswith(_ENV_PREFIXES) or upper in _SENSITIVE_ENV_KEYS:
            monkeypatch.delenv(key, raising=False)

    monkeypatch.setitem(Settings.model_config, "env_file", None)
    get_settings.cache_clear()

    def _block_network(*args, **kwargs):
        raise RuntimeError("Network calls are disabled during tests.")

    monkeypatch.setattr(socket, "create_connection", _block_network)
    monkeypatch.setattr(socket.socket, "connect", _block_network)
    monkeypatch.setattr(socket.socket, "connect_ex", _block_network)
    monkeypatch.setattr(urllib.request, "urlopen", _block_network)

    try:
        import httplib2

        monkeypatch.setattr(httplib2.Http, "request", _block_network)
    except ImportError:
        pass

    try:
        import httpx

        monkeypatch.setattr(httpx.Client, "send", _block_network)
        monkeypatch.setattr(httpx.AsyncClient, "send", _block_network)
    except ImportError:
        pass

    try:
        import requests

        monkeypatch.setattr(requests.Session, "request", _block_network)
    except ImportError:
        pass

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow

        monkeypatch.setattr(InstalledAppFlow, "run_local_server", _block_network)
    except ImportError:
        pass

    try:
        from google.auth.transport.requests import Request

        monkeypatch.setattr(Request, "__call__", _block_network)
    except ImportError:
        pass

    yield

    get_settings.cache_clear()
