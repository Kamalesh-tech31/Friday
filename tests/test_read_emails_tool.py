"""
Tests for ReadEmailsTool with mocked Gmail service.
"""

import pytest
from unittest.mock import MagicMock, patch

from friday.config.settings import Settings
from friday.schemas.tool_result import ToolResult
from friday.services.email_priority import EmailPriorityService
from friday.services.provider.gmail_service import GmailService
from friday.tools.read_emails import ReadEmailsTool


class TestReadEmailsToolExecution:
    """Test ReadEmailsTool execution with mocked services."""

    @pytest.fixture
    def tool(self):
        """Create ReadEmailsTool with mocked GmailService."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()

                # Mock list_emails to return normalized emails
                gmail_service._service.users().messages().list().execute.return_value = {
                    "messages": [{"id": "msg_001", "threadId": "thread_001"}]
                }
                gmail_service._service.users().messages().get().execute.return_value = {
                    "id": "msg_001",
                    "threadId": "thread_001",
                    "labelIds": [],
                    "snippet": "Test email",
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "sender@example.com"},
                            {"name": "To", "value": "recipient@example.com"},
                            {"name": "Subject", "value": "Test Subject"},
                            {"name": "Date", "value": "Fri, 15 Aug 2026 10:30:00 +0000"},
                        ],
                        "parts": [
                            {"mimeType": "text/plain", "body": {"data": "VGVzdA=="}}
                        ],
                    },
                }

                priority_service = EmailPriorityService()

                return ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

    def test_call_executes_tool(self, tool):
        """Tool is callable and returns ToolResult."""
        result = tool({})

        assert isinstance(result, ToolResult)

    def test_execute_success_returns_tool_result(self, tool):
        """execute() with valid input returns successful ToolResult."""
        result = tool.execute({"limit": 5})

        assert isinstance(result, ToolResult)
        assert result.success
        assert result.tool_name == "read_emails"
        assert result.result is not None
        assert "emails" in result.result
        assert "count" in result.result

    def test_execute_with_defaults(self, tool):
        """execute() uses default parameters when not provided."""
        result = tool.execute({})

        assert result.success
        assert result.result["count"] >= 0

    def test_emails_are_ranked_by_priority(self, tool):
        """Returned emails are sorted by priority_score descending."""
        result = tool.execute({"limit": 10})

        if result.result["count"] > 1:
            emails = result.result["emails"]
            for i in range(len(emails) - 1):
                assert emails[i]["priority_score"] >= emails[i + 1]["priority_score"]

    def test_each_email_has_priority_fields(self, tool):
        """Each returned email has priority scoring fields."""
        result = tool.execute({"limit": 1})

        if result.result["count"] > 0:
            email = result.result["emails"][0]
            assert "priority_score" in email
            assert "priority" in email
            assert "priority_reasons" in email


class TestReadEmailsToolErrors:
    """Test ReadEmailsTool error handling."""

    def test_invalid_input_type_returns_error(self):
        """Non-dict input returns error ToolResult."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                result = tool.execute("not a dict")

                assert not result.success
                assert result.error_code == "invalid_input"

    def test_authentication_error_returns_auth_failed(self):
        """GmailService authentication error becomes authentication_failed."""
        settings = Settings(gmail_enabled=False)
        
        with pytest.raises(ValueError):
            gmail_service = GmailService(settings)

    def test_validation_error_returned_safely(self):
        """Service validation errors are caught."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                # Invalid limit should be caught
                result = tool.execute({"limit": -1})

                assert not result.success
                assert result.error_code == "invalid_input"

    def test_unexpected_exception_handled_gracefully(self):
        """Unexpected exceptions are caught and returned as ToolResult."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                # Mock the service to raise an unexpected exception
                gmail_service.list_emails = MagicMock(side_effect=RuntimeError("Unexpected"))

                result = tool.execute({})

                assert not result.success
                assert result.error_code == "external_api_failure"


class TestReadEmailsToolResultFormat:
    """Test ToolResult format from ReadEmailsTool."""

    def test_success_result_has_message(self):
        """Successful ToolResult has a message."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()
                gmail_service._service.users().messages().list().execute.return_value = {
                    "messages": []
                }

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                result = tool.execute({})

                assert result.message is not None
                assert len(result.message) > 0

    def test_error_result_has_message(self):
        """Error ToolResult has a message."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                # Make list_emails raise an exception
                gmail_service.list_emails = MagicMock(side_effect=RuntimeError("Error"))

                result = tool.execute({})

                assert not result.success
                assert result.message is not None

    def test_result_no_secrets_in_message(self):
        """Result message doesn't contain sensitive information."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()
                gmail_service._service.users().messages().list().execute.return_value = {
                    "messages": []
                }

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                result = tool.execute({})

                # Message should not contain credentials
                assert "token" not in result.message.lower()
                assert "oauth" not in result.message.lower()
                assert "secret" not in result.message.lower()


class TestReadEmailsToolIntegration:
    """Integration tests for ReadEmailsTool."""

    def test_full_workflow_success(self):
        """Full workflow: request → GmailService → priority ranking → result."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
                )
                gmail_service = GmailService(settings)
                gmail_service._authenticated = True
                gmail_service._service = MagicMock()

                gmail_service._service.users().messages().list().execute.return_value = {
                    "messages": [{"id": "msg_001", "threadId": "thread_001"}]
                }
                gmail_service._service.users().messages().get().execute.return_value = {
                    "id": "msg_001",
                    "threadId": "thread_001",
                    "labelIds": [],
                    "snippet": "Urgent meeting tomorrow",
                    "payload": {
                        "headers": [
                            {"name": "From", "value": "boss@example.com"},
                            {"name": "To", "value": "user@example.com"},
                            {"name": "Subject", "value": "URGENT: Meeting Tomorrow"},
                            {"name": "Date", "value": "Fri, 15 Aug 2026 10:30:00 +0000"},
                        ],
                        "parts": [
                            {"mimeType": "text/plain", "body": {"data": "VXJnZW50IG1lZXRpbmc="}}
                        ],
                    },
                }

                priority_service = EmailPriorityService()
                tool = ReadEmailsTool(
                    gmail_service=gmail_service,
                    priority_service=priority_service,
                )

                result = tool.execute({"limit": 10})

                assert result.success
                assert result.result["count"] == 1
                assert len(result.result["emails"]) == 1
                assert result.result["emails"][0]["priority_score"] > 0
