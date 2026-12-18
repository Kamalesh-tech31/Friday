import logging
from unittest.mock import MagicMock

import pytest

from friday.config.settings import Settings
from friday.exceptions.service import ProviderError
from friday.services.provider.gmail_service import GmailService
from friday.services.resolution_sync import ResolutionSyncService


class TestPhase5HGmailResolutionSync:
    def test_gmail_mark_as_read_not_permitted_in_readonly_mode(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        service._authenticated = True
        service._service = MagicMock()

        with pytest.raises(ProviderError, match="not permitted in read-only mode"):
            service.mark_as_read("msg_123")

        service._service.users().messages().modify.assert_not_called()

    def test_resolution_sync_service_skips_in_readonly_mode_and_logs(self, caplog):
        provider = MagicMock()
        sync = ResolutionSyncService(provider=provider)

        with caplog.at_level(logging.INFO):
            result = sync.sync_resolved("msg_123")

        provider.mark_as_read.assert_not_called()
        assert result.success is False
        assert result.provider == "gmail"
        assert result.email_id == "msg_123"
        assert result.action == "mark_as_read"
        assert result.error_code == "read_only_mode"
        assert "skipped" in result.message.lower()
        assert "skipped" in caplog.text.lower()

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
