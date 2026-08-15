"""
Tests for GmailService with real OAuth 2.0 implementation.

These tests mock the OAuth flow and Gmail API to avoid requiring
real credentials during testing.
"""

import pytest
from unittest.mock import MagicMock, patch

from jarvis.config.settings import Settings
from jarvis.exceptions.service import (
    AuthenticationError,
    ValidationError,
)
from jarvis.services.provider.gmail_service import GmailService


class TestGmailServiceAuthentication:
    """Test Gmail authentication with OAuth 2.0."""

    def test_init_requires_gmail_enabled(self):
        """GmailService raises if Gmail not enabled."""
        settings = Settings(gmail_enabled=False)

        with pytest.raises(ValueError, match="not enabled"):
            GmailService(settings)

    def test_init_with_gmail_enabled(self):
        """GmailService initializes with Gmail enabled."""
        settings = Settings(
            gmail_enabled=True,
            gmail_oauth_client_config="~/.jarvis/oauth_client_config.json",
            gmail_credentials_path="~/.jarvis/gmail_credentials.json",
        )
        service = GmailService(settings)

        assert service.config == settings
        assert not service._authenticated


class TestGmailServiceInputValidation:
    """Test input validation for list_emails."""

    @pytest.fixture
    def service(self):
        """Create service with mocked authentication."""
        with patch("jarvis.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("jarvis.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.jarvis/oauth_client_config.json",
                    gmail_credentials_path="~/.jarvis/gmail_credentials.json",
                )
                service = GmailService(settings)
                # Mock authentication
                service._authenticated = True
                service._service = MagicMock()
                return service

    def test_list_emails_invalid_limit_type(self, service):
        """list_emails rejects non-integer limit."""
        with pytest.raises(ValidationError, match="limit"):
            service.list_emails(limit="invalid")

    def test_list_emails_invalid_limit_negative(self, service):
        """list_emails rejects negative limit."""
        with pytest.raises(ValidationError, match="limit"):
            service.list_emails(limit=-1)

    def test_list_emails_invalid_limit_zero(self, service):
        """list_emails rejects zero limit."""
        with pytest.raises(ValidationError, match="limit"):
            service.list_emails(limit=0)

    def test_list_emails_limit_exceeds_maximum(self, service):
        """list_emails rejects limit > 100."""
        with pytest.raises(ValidationError, match="exceed 100"):
            service.list_emails(limit=101)

    def test_list_emails_invalid_unread_only_type(self, service):
        """list_emails rejects non-boolean unread_only."""
        with pytest.raises(ValidationError, match="unread_only"):
            service.list_emails(unread_only="yes")

    def test_list_emails_accepts_valid_limit(self, service):
        """list_emails accepts valid limit values."""
        # Setup mock to return empty list
        service._service.users().messages().list().execute.return_value = {"messages": []}

        # Should not raise
        service.list_emails(limit=1)
        service.list_emails(limit=50)
        service.list_emails(limit=100)


class TestEmailNormalization:
    """Test email response normalization."""

    @pytest.fixture
    def service(self):
        """Create service with mocked Gmail API."""
        with patch("jarvis.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("jarvis.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.jarvis/oauth_client_config.json",
                    gmail_credentials_path="~/.jarvis/gmail_credentials.json",
                )
                service = GmailService(settings)
                service._authenticated = True
                service._service = MagicMock()
                return service

    def _create_mock_gmail_message(self, unread=False):
        """Helper to create mock Gmail message."""
        return {
            "id": "msg_001",
            "threadId": "thread_001",
            "labelIds": ["UNREAD"] if unread else ["INBOX"],
            "snippet": "This is a test email snippet",
            "payload": {
                "headers": [
                    {"name": "From", "value": "sender@example.com"},
                    {"name": "To", "value": "recipient@example.com"},
                    {"name": "Subject", "value": "Test Subject"},
                    {"name": "Date", "value": "Fri, 15 Aug 2026 10:30:00 +0000"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {"data": "VGhpcyBpcyBhIHRlc3QgZW1haWwgYm9keQ=="},
                    }
                ],
            },
        }

    def test_email_normalization_fields(self, service):
        """Normalized email has all required fields."""
        mock_message = self._create_mock_gmail_message()
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_001", "threadId": "thread_001"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        emails = service.list_emails(limit=1)

        assert len(emails) == 1
        email = emails[0]

        required_fields = [
            "id",
            "thread_id",
            "sender",
            "recipients",
            "subject",
            "snippet",
            "body",
            "timestamp",
            "is_read",
            "labels",
        ]

        for field in required_fields:
            assert field in email, f"Missing field: {field}"

    def test_email_field_types(self, service):
        """Email fields have correct types."""
        mock_message = self._create_mock_gmail_message()
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_001", "threadId": "thread_001"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        emails = service.list_emails(limit=1)
        email = emails[0]

        assert isinstance(email["id"], str)
        assert isinstance(email["thread_id"], str)
        assert isinstance(email["sender"], str)
        assert isinstance(email["recipients"], list)
        assert isinstance(email["subject"], str)
        assert isinstance(email["snippet"], str)
        assert isinstance(email["body"], str)
        assert isinstance(email["timestamp"], str)
        assert isinstance(email["is_read"], bool)
        assert isinstance(email["labels"], list)

    def test_unread_email_is_read_false(self, service):
        """Unread emails have is_read=False."""
        mock_message = self._create_mock_gmail_message(unread=True)
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_001", "threadId": "thread_001"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        emails = service.list_emails(limit=1)

        assert emails[0]["is_read"] == False

    def test_read_email_is_read_true(self, service):
        """Read emails have is_read=True."""
        mock_message = self._create_mock_gmail_message(unread=False)
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_001", "threadId": "thread_001"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        emails = service.list_emails(limit=1)

        assert emails[0]["is_read"] == True

    def test_empty_email_list(self, service):
        """list_emails handles empty response."""
        service._service.users().messages().list().execute.return_value = {}

        emails = service.list_emails(limit=10)

        assert isinstance(emails, list)
        assert len(emails) == 0

    def test_multiple_emails_retrieved(self, service):
        """list_emails retrieves multiple emails."""
        service._service.users().messages().list().execute.return_value = {
            "messages": [
                {"id": "msg_001", "threadId": "thread_001"},
                {"id": "msg_002", "threadId": "thread_002"},
            ]
        }
        service._service.users().messages().get().execute.side_effect = [
            self._create_mock_gmail_message(),
            self._create_mock_gmail_message(),
        ]

        emails = service.list_emails(limit=2)

        assert len(emails) == 2


class TestNoCredentialLeakage:
    """Verify credentials never leak into returned data."""

    @pytest.fixture
    def service(self):
        """Create service with mocked Gmail API."""
        with patch("jarvis.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("jarvis.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.jarvis/oauth_client_config.json",
                    gmail_credentials_path="~/.jarvis/gmail_credentials.json",
                )
                service = GmailService(settings)
                service._authenticated = True
                service._service = MagicMock()
                return service

    def test_authorization_headers_not_in_response(self, service):
        """Authorization headers are not included in normalized response."""
        mock_message = {
            "id": "msg_001",
            "threadId": "thread_001",
            "labelIds": [],
            "snippet": "Test",
            "payload": {
                "headers": [
                    {"name": "From", "value": "sender@example.com"},
                    {"name": "Authorization", "value": "Bearer SECRET_TOKEN"},
                    {"name": "Subject", "value": "Test"},
                    {"name": "Date", "value": "Fri, 15 Aug 2026 10:30:00 +0000"},
                ],
            },
        }
        service._service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg_001", "threadId": "thread_001"}]
        }
        service._service.users().messages().get().execute.return_value = mock_message

        emails = service.list_emails(limit=1)

        # Check that sensitive headers are not exposed
        email = emails[0]
        email_str = str(email)
        assert "Bearer" not in email_str
        assert "SECRET_TOKEN" not in email_str
        assert "Authorization" not in email_str
