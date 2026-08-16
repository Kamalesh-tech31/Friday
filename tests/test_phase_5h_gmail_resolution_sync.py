from unittest.mock import MagicMock

from googleapiclient.errors import HttpError

from jarvis.config.settings import Settings
from jarvis.schemas.sync_result import SyncResult
from jarvis.services.provider.gmail_service import GmailService
from jarvis.services.resolution_sync import ResolutionSyncService


class TestPhase5HGmailResolutionSync:
    def test_gmail_mark_as_read_success(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        service._authenticated = True
        service._service = MagicMock()

        result = service.mark_as_read("msg_123")

        assert result.success is True
        assert result.provider == "gmail"
        assert result.email_id == "msg_123"
        assert result.action == "mark_as_read"
        service._service.users().messages().modify.assert_called_once_with(
            userId="me",
            id="msg_123",
            body={"removeLabelIds": ["UNREAD"]},
        )

    def test_resolution_sync_service_uses_provider_boundary(self):
        provider = MagicMock()
        provider.mark_as_read.return_value = SyncResult(
            success=True,
            provider="gmail",
            email_id="msg_123",
            action="mark_as_read",
            error_code=None,
            message="Email marked as read in Gmail.",
        )

        sync = ResolutionSyncService(provider=provider)
        result = sync.sync_resolved("msg_123")

        provider.mark_as_read.assert_called_once_with("msg_123")
        assert result == provider.mark_as_read.return_value

    def test_blank_email_id_is_sanitized(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)

        result = service.mark_as_read("   ")

        assert result.success is False
        assert result.provider == "gmail"
        assert result.email_id == "unknown"
        assert result.error_code == "message_not_found"

    def test_http_error_permission_denied_is_sanitized(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        service._authenticated = True
        service._service = MagicMock()

        mock_resp = MagicMock()
        mock_resp.status = 403
        mock_resp.reason = "Forbidden"
        service._service.users().messages().modify().execute.side_effect = HttpError(
            resp=mock_resp,
            content=b'{"error": {"message": "Forbidden"}}',
        )

        result = service.mark_as_read("msg_456")

        assert result.success is False
        assert result.provider == "gmail"
        assert result.email_id == "msg_456"
        assert result.error_code == "permission_denied"
        assert "Permission denied" in result.message

    def test_resolution_sync_service_sanitizes_blank_identifier(self):
        provider = MagicMock()
        sync = ResolutionSyncService(provider=provider)

        result = sync.sync_resolved("   ")

        assert result.success is False
        assert result.provider == "gmail"
        assert result.email_id == "unknown"
        assert result.action == "mark_as_read"
        assert result.error_code == "message_not_found"
        provider.mark_as_read.assert_not_called()
