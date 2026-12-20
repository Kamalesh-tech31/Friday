"""
Google OAuth 2.0 authorization flow helper.

This module encapsulates the OAuth 2.0 user authentication process,
including local authorization server, credential caching, and refresh.
"""

import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from friday.config.settings import ensure_migrated_friday_home
from friday.exceptions.service import AuthenticationError, ProviderError
from friday.services.provider.http_retry import (
    HTTP_TIMEOUT_SECONDS,
    TimeoutRequest,
    retry_refresh,
)

logger = logging.getLogger(__name__)


def _restrict_windows_permissions(path: Path) -> None:
    """Restrict file ACLs to the current Windows user; warn and continue on failure."""
    icacls_exe = shutil.which("icacls")
    username = os.environ.get("USERNAME", "")
    userdomain = os.environ.get("USERDOMAIN", "")
    principal = f"{userdomain}\\{username}" if (userdomain and username) else username

    if not icacls_exe or not principal:
        logger.warning(
            "Unable to restrict credential cache file permissions on Windows; "
            "continuing without ACL change."
        )
        return

    try:
        result = subprocess.run(
            [icacls_exe, str(path), "/inheritance:r", "/grant:r", f"{principal}:F"],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        logger.warning(
            "Unable to restrict credential cache file permissions via icacls; "
            "continuing without ACL change."
        )
        return

    if result.returncode != 0:
        logger.warning(
            "Unable to restrict credential cache file permissions via icacls; "
            "continuing without ACL change."
        )


class OAuthFlowHelper:
    """
    Manages Google OAuth 2.0 user authorization flow.

    Responsibilities:
    - Load OAuth client configuration
    - Initiate authorization flow (browser-based)
    - Cache user credentials
    - Refresh expired tokens
    - Load cached credentials

    Does NOT know about:
    - Gmail API specifics
    - FridayState or LangGraph
    - Mother, Planner, Router, ExecutionEngine
    """

    # Gmail read-only scope (no message or label modifications permitted)
    GMAIL_READONLY_SCOPE = ["https://www.googleapis.com/auth/gmail.readonly"]

    def __init__(
        self,
        oauth_client_config_path: str,
        credentials_cache_path: str,
        scopes: Optional[list[str]] = None,
    ):
        """
        Initialize OAuth flow helper.

        Args:
            oauth_client_config_path: Path to OAuth2 client config JSON
            credentials_cache_path: Path to cache user credentials
            scopes: OAuth scopes to request (default: Gmail read-only)

        Raises:
            ValueError: If paths are empty or invalid
            FileNotFoundError: If oauth_client_config_path does not exist
        """
        if not oauth_client_config_path or not credentials_cache_path:
            raise ValueError("oauth_client_config_path and credentials_cache_path required")

        ensure_migrated_friday_home()

        self.oauth_client_config_path = Path(oauth_client_config_path).expanduser()
        self.credentials_cache_path = Path(credentials_cache_path).expanduser()
        self.scopes = scopes or self.GMAIL_READONLY_SCOPE

        if not self.oauth_client_config_path.exists():
            raise FileNotFoundError(
                f"OAuth client config not found: {self.oauth_client_config_path}\n"
                "Please download your OAuth2 client credentials from Google Cloud Console."
            )

    def get_credentials(self) -> Credentials:
        """
        Get valid Google credentials for OAuth2 operations.

        Flow:
        1. Try to load cached credentials from disk
        2. If cached, check if expired and refresh if needed
        3. If no cached credentials, start authorization flow
        4. Cache the resulting credentials
        5. Return credentials

        Returns:
            Credentials object ready for Gmail API calls

        Raises:
            FileNotFoundError: If OAuth client config not found
            ValueError: If authorization denied or invalid
            Exception: If browser-based authorization fails
        """
        # Try to load cached credentials
        if self.credentials_cache_path.exists():
            cached_creds = self._load_cached_credentials()
            if cached_creds:
                # Credentials exist and are valid or refreshed
                return cached_creds

        # No valid cached credentials; start authorization flow
        creds = self._run_authorization_flow()
        self._save_credentials(creds)
        return creds

    def _load_cached_credentials(self) -> Optional[Credentials]:
        """
        Load cached credentials from disk.

        If credentials are invalid or expired, attempt to refresh them with
        bounded retries and persist refreshed tokens back to disk.
        Raises AuthenticationError when the refresh token is revoked, expired,
        or missing so the caller can prompt re-authentication without silently
        launching a browser flow.

        Returns:
            Valid Credentials or None if cache is missing/corrupt
        """
        try:
            creds = Credentials.from_authorized_user_file(
                self.credentials_cache_path, scopes=self.scopes
            )
        except (FileNotFoundError, json.JSONDecodeError, ValueError):
            # Cached file missing or invalid; return None to trigger new auth
            return None

        if not creds.valid:
            if creds.refresh_token:
                try:
                    retry_refresh(
                        lambda: creds.refresh(
                            TimeoutRequest(timeout=HTTP_TIMEOUT_SECONDS)
                        )
                    )
                except RefreshError as exc:
                    if getattr(exc, "retryable", False):
                        raise ProviderError(
                            "Unable to refresh Google OAuth token due to a transient error. "
                            "Please try again later."
                        ) from None
                    raise AuthenticationError(
                        "Google OAuth refresh token is expired or revoked. "
                        "Please re-authenticate."
                    ) from None
                self._save_credentials(creds)
            else:
                raise AuthenticationError(
                    "Stored Google OAuth credentials are invalid and have no refresh token. "
                    "Please re-authenticate."
                )

        return creds

    def _run_authorization_flow(self) -> Credentials:
        """
        Run Google OAuth2 authorization flow (browser-based).

        Opens user's browser to authorize the application.
        User grants permission, browser redirects to local callback.
        Credentials are returned.

        Returns:
            Authorized Credentials object

        Raises:
            ValueError: If user denies authorization
            Exception: If browser flow fails
        """
        # Load client configuration
        with open(self.oauth_client_config_path) as f:
            client_config = json.load(f)

        # Create OAuth flow
        flow = InstalledAppFlow.from_client_config(
            client_config, scopes=self.scopes
        )

        # Run local authorization server and browser redirect
        creds = flow.run_local_server(port=8080, open_browser=True)

        return creds

    def _save_credentials(self, creds: Credentials) -> None:
        """
        Atomically save credentials to cache file with owner-only permissions.

        Creates parent directories if needed.
        Credentials are saved in JSON format for reload.

        Args:
            creds: Credentials to save
        """
        # Create parent directories if needed
        target = self.credentials_cache_path
        target.parent.mkdir(parents=True, exist_ok=True)

        tmp_path: Optional[Path] = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=target.parent,
                prefix=f".{target.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(creds.to_json())
                tmp_file.flush()
                os.fsync(tmp_file.fileno())

            if os.name == "nt":
                _restrict_windows_permissions(tmp_path)
            else:
                os.chmod(tmp_path, 0o600)

            os.replace(tmp_path, target)
            tmp_path = None
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)

    def clear_cached_credentials(self) -> None:
        """
        Remove cached credentials file.

        Used for logout or authorization reset.
        Next call to get_credentials() will trigger new authorization.
        """
        if self.credentials_cache_path.exists():
            self.credentials_cache_path.unlink()
