"""
Gmail service integration using real OAuth 2.0 and Gmail API.

This module encapsulates all Gmail-specific operations:
- User OAuth 2.0 authentication
- Gmail API client creation
- Email retrieval
- Response normalization

Does NOT know about:
- Mother, Planner, Router
- ExecutionEngine, ToolRegistry
- LangGraph workflow or JarvisState
- ReadEmailsTool details
"""

import os
from datetime import datetime
from typing import Any, Optional
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.auth.exceptions import RefreshError

from jarvis.config.settings import Settings
from jarvis.exceptions.service import (
    AuthenticationError,
    ProviderError,
    ValidationError,
    TimeoutError as JarvisTimeoutError,
)
from jarvis.schemas.sync_result import SyncResult
from jarvis.services.provider.oauth_flow import OAuthFlowHelper


class GmailService:
    """
    Gmail API integration with OAuth 2.0 user authentication.

    Responsibilities:
    - User OAuth 2.0 authorization
    - Gmail API client initialization
    - Email retrieval (list_emails, get_email)
    - Response normalization to internal format
    - Error translation to internal exceptions

    Does NOT:
    - Manage LangGraph state
    - Know about Planner, Router, ExecutionEngine
    - Store credentials in state
    - Perform write operations (read-only)
    """

    GMAIL_API_VERSION = "v1"
    DEFAULT_LIMIT = 20
    MAX_LIMIT = 100

    def __init__(self, config: Settings):
        """
        Initialize Gmail service with OAuth configuration.

        Args:
            config: Settings object containing paths and configuration

        Raises:
            ValueError: If Gmail not enabled or paths invalid
            FileNotFoundError: If OAuth client config not found
        """
        if not config.gmail_enabled:
            raise ValueError("Gmail service is not enabled in configuration")

        self.config = config
        self._service = None
        self._oauth_helper = None
        self._authenticated = False

    def authenticate(self) -> None:
        """
        Authenticate with Gmail using OAuth 2.0.

        Flow:
        1. Initialize OAuth helper with client config and cache paths
        2. Request credentials (may trigger browser authorization)
        3. Build Gmail API client
        4. Mark as authenticated

        Raises:
            FileNotFoundError: If OAuth client config not found
            AuthenticationError: If OAuth authorization fails
            ProviderError: If Gmail API client creation fails
        """
        try:
            # Expand paths (handle ~ for home directory)
            oauth_config_path = os.path.expanduser(self.config.gmail_oauth_client_config)
            credentials_path = os.path.expanduser(self.config.gmail_credentials_path)

            # Validate OAuth client config exists
            if not os.path.exists(oauth_config_path):
                raise FileNotFoundError(
                    f"OAuth client config not found at: {oauth_config_path}\n"
                    "Please download your OAuth2 credentials from Google Cloud Console."
                )

            # Initialize OAuth flow helper
            self._oauth_helper = OAuthFlowHelper(
                oauth_client_config_path=oauth_config_path,
                credentials_cache_path=credentials_path,
                scopes=["https://www.googleapis.com/auth/gmail.modify"],
            )

            # Get valid credentials (may trigger browser authorization)
            creds = self._oauth_helper.get_credentials()

            # Build Gmail API client
            self._service = build(
                "gmail",
                self.GMAIL_API_VERSION,
                credentials=creds,
                cache_discovery=False,
            )

            self._authenticated = True

        except FileNotFoundError as e:
            raise FileNotFoundError(str(e)) from e
        except (ValueError, Exception) as e:
            if "Authorization denied" in str(e) or "invalid_grant" in str(e):
                raise AuthenticationError(
                    "OAuth authorization denied or invalid. "
                    "Please check your credentials and try again."
                ) from e
            raise AuthenticationError(f"Authentication failed: {str(e)}") from e

    def list_emails(
        self,
        limit: int = DEFAULT_LIMIT,
        unread_only: bool = False,
        query: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Retrieve emails from Gmail.

        Args:
            limit: Maximum number of emails (1-100, default 20)
            unread_only: If True, only unread emails
            query: Optional Gmail query filter (e.g., 'from:sender@example.com')

        Returns:
            List of normalized email dictionaries with fields:
            - id: Gmail message ID
            - thread_id: Gmail thread ID
            - sender: From address
            - recipients: List of To addresses (if available)
            - subject: Email subject
            - snippet: Email snippet
            - body: Full email body (or empty if not fetched)
            - timestamp: ISO 8601 timestamp
            - is_read: Boolean read status
            - labels: List of Gmail labels

        Raises:
            AuthenticationError: If not authenticated or auth expired
            ValidationError: If inputs invalid
            ProviderError: If Gmail API fails
            JarvisTimeoutError: If request times out
        """
        # Lazy authentication
        if not self._authenticated:
            self.authenticate()

        # Validate inputs
        if not isinstance(limit, int) or limit < 1:
            raise ValidationError("limit must be a positive integer")

        if limit > self.MAX_LIMIT:
            raise ValidationError(f"limit must not exceed {self.MAX_LIMIT}")

        if not isinstance(unread_only, bool):
            raise ValidationError("unread_only must be a boolean")

        try:
            # Build Gmail query
            gmail_query = ""
            if unread_only:
                gmail_query = "is:unread"
            if query:
                gmail_query += f" {query}" if gmail_query else query

            # List messages
            results = self._service.users().messages().list(
                userId="me",
                q=gmail_query if gmail_query else None,
                maxResults=limit,
                fields="messages(id,threadId)",
            ).execute()

            messages = results.get("messages", [])

            # Fetch full message details for each
            emails = []
            for msg in messages:
                try:
                    email = self._get_message_details(msg["id"])
                    if email:
                        emails.append(email)
                except Exception as e:
                    # Skip problematic messages but continue
                    continue

            return emails

        except HttpError as e:
            error_content = e.content.decode() if isinstance(e.content, bytes) else str(e.content)
            if "Invalid Credentials" in error_content or 401 in e.resp.status:
                raise AuthenticationError("Gmail authentication failed or expired") from e
            raise ProviderError(f"Gmail API error: {str(e)}") from e
        except RefreshError as e:
            raise AuthenticationError(f"Token refresh failed: {str(e)}") from e
        except TimeoutError as e:
            raise JarvisTimeoutError(f"Gmail request timed out: {str(e)}") from e
        except Exception as e:
            raise ProviderError(f"Gmail retrieval failed: {str(e)}") from e

    def mark_as_read(self, email_id: str) -> SyncResult:
        """Mark a Gmail message as read by removing the UNREAD label.

        This is intentionally a one-directional provider sync side effect used after a
        user-approved Jarvis resolution. It does not alter Jarvis workflow state.
        """
        normalized_id = (email_id or "").strip()
        if not normalized_id:
            return SyncResult(
                success=False,
                provider="gmail",
                email_id="unknown",
                action="mark_as_read",
                error_code="message_not_found",
                message="Email identifier is required.",
            )

        if not self._authenticated:
            try:
                self.authenticate()
            except Exception:
                return SyncResult(
                    success=False,
                    provider="gmail",
                    email_id=normalized_id,
                    action="mark_as_read",
                    error_code="authentication_failed",
                    message="Authentication failed.",
                )

        try:
            self._service.users().messages().modify(
                userId="me",
                id=normalized_id,
                body={"removeLabelIds": ["UNREAD"]},
            ).execute()
            return SyncResult(
                success=True,
                provider="gmail",
                email_id=normalized_id,
                action="mark_as_read",
                error_code=None,
                message="Email marked as read in Gmail.",
            )
        except HttpError as e:
            error_content = e.content.decode() if isinstance(e.content, bytes) else str(e.content)
            lowered = error_content.lower()
            if "permission" in lowered or "forbidden" in lowered or "insufficient" in lowered:
                return SyncResult(
                    success=False,
                    provider="gmail",
                    email_id=email_id,
                    action="mark_as_read",
                    error_code="permission_denied",
                    message="Permission denied by Gmail.",
                )
            if "not found" in lowered or "message not found" in lowered or e.resp.status == 404:
                return SyncResult(
                    success=False,
                    provider="gmail",
                    email_id=email_id,
                    action="mark_as_read",
                    error_code="message_not_found",
                    message="Gmail message was not found.",
                )
            if "invalid credentials" in lowered or 401 == e.resp.status:
                return SyncResult(
                    success=False,
                    provider="gmail",
                    email_id=email_id,
                    action="mark_as_read",
                    error_code="authentication_failed",
                    message="Gmail authentication failed.",
                )
            return SyncResult(
                success=False,
                provider="gmail",
                email_id=email_id,
                action="mark_as_read",
                error_code="provider_failure",
                message="Gmail provider failed to update message state.",
            )
        except TimeoutError:
            return SyncResult(
                success=False,
                provider="gmail",
                email_id=email_id,
                action="mark_as_read",
                error_code="timeout",
                message="Gmail request timed out.",
            )
        except Exception:
            return SyncResult(
                success=False,
                provider="gmail",
                email_id=email_id,
                action="mark_as_read",
                error_code="provider_failure",
                message="Gmail provider failure.",
            )

    def _get_message_details(self, message_id: str) -> Optional[dict[str, Any]]:
        """
        Fetch full details for a single Gmail message.

        Args:
            message_id: Gmail message ID

        Returns:
            Normalized email dict or None if fetch fails

        Raises:
            ProviderError: If Gmail API fails
        """
        try:
            message = self._service.users().messages().get(
                userId="me",
                id=message_id,
                format="full",
            ).execute()

            return self._normalize_gmail_message(message)

        except HttpError as e:
            raise ProviderError(f"Failed to fetch message {message_id}: {str(e)}") from e

    def _normalize_gmail_message(self, raw_message: dict[str, Any]) -> dict[str, Any]:
        """
        Normalize Gmail API message to internal email format.

        Extracts relevant fields from Gmail API response and maps to
        Jarvis internal representation. Raw Gmail objects never escape
        this service boundary.

        Args:
            raw_message: Raw Gmail API message object

        Returns:
            Normalized email dict with fields:
            - id
            - thread_id
            - sender
            - recipients
            - subject
            - snippet
            - body
            - timestamp
            - is_read
            - labels
        """
        msg_id = raw_message.get("id", "")
        thread_id = raw_message.get("threadId", "")
        headers = raw_message.get("payload", {}).get("headers", [])

        # Extract header fields
        header_map = {h["name"]: h["value"] for h in headers}

        sender = header_map.get("From", "")
        recipients = self._parse_recipients(header_map.get("To", ""))
        subject = header_map.get("Subject", "")
        timestamp_str = header_map.get("Date", "")

        # Get snippet from Gmail
        snippet = raw_message.get("snippet", "")

        # Extract body text
        body = self._extract_body(raw_message.get("payload", {}))

        # Parse timestamp
        timestamp = self._parse_timestamp(timestamp_str)

        # Check read status (UNREAD label indicates unread)
        labels = raw_message.get("labelIds", [])
        is_read = "UNREAD" not in labels

        return {
            "id": msg_id,
            "thread_id": thread_id,
            "sender": sender,
            "recipients": recipients,
            "subject": subject,
            "snippet": snippet,
            "body": body,
            "timestamp": timestamp,
            "is_read": is_read,
            "labels": labels,
        }

    def _extract_body(self, payload: dict[str, Any]) -> str:
        """
        Extract email body text from Gmail payload.

        Handles both simple messages and multipart messages.
        Returns text or empty string if not available.

        Args:
            payload: Gmail message payload dict

        Returns:
            Email body text (or empty string)
        """
        # Check for simple body
        if "data" in payload:
            import base64
            try:
                return base64.urlsafe_b64decode(payload["data"]).decode("utf-8", errors="replace")
            except Exception:
                return ""

        # Check for multipart body (parts)
        parts = payload.get("parts", [])
        for part in parts:
            mime_type = part.get("mimeType", "")
            if mime_type == "text/plain":
                if "data" in part.get("body", {}):
                    import base64
                    try:
                        return base64.urlsafe_b64decode(
                            part["body"]["data"]
                        ).decode("utf-8", errors="replace")
                    except Exception:
                        continue

        return ""

    def _parse_recipients(self, recipients_str: str) -> list[str]:
        """
        Parse email recipients from To header.

        Handles multiple recipients separated by commas.

        Args:
            recipients_str: To header value

        Returns:
            List of email addresses
        """
        if not recipients_str:
            return []

        # Simple split on comma; more sophisticated parsing could be added
        return [addr.strip() for addr in recipients_str.split(",") if addr.strip()]

    def _parse_timestamp(self, date_str: str) -> str:
        """
        Parse email timestamp to ISO 8601 format.

        Handles RFC 2822 date format from Gmail.

        Args:
            date_str: Date header value

        Returns:
            ISO 8601 timestamp string (or current time if parse fails)
        """
        if not date_str:
            return datetime.utcnow().isoformat() + "Z"

        try:
            from email.utils import parsedate_to_datetime
            dt = parsedate_to_datetime(date_str)
            return dt.isoformat()
        except Exception:
            return datetime.utcnow().isoformat() + "Z"
