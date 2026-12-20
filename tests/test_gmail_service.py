"""
Tests for GmailService with real OAuth 2.0 implementation.

These tests mock the OAuth flow and Gmail API to avoid requiring
real credentials during testing.
"""

import pytest
from unittest.mock import MagicMock, patch
from googleapiclient.errors import HttpError

from friday.config.settings import Settings
from friday.exceptions.service import (
    AuthenticationError,
    ProviderError,
    ValidationError,
)
from friday.services.provider.gmail_service import GmailService
from friday.services.provider.oauth_flow import OAuthFlowHelper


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
            gmail_oauth_client_config="~/.friday/oauth_client_config.json",
            gmail_credentials_path="~/.friday/gmail_credentials.json",
        )
        service = GmailService(settings)

        assert service.config == settings
        assert not service._authenticated

    def test_oauth_flow_raises_clear_error_when_legacy_jarvis_dir_unmigrated(self, tmp_path):
        """OAuthFlowHelper raises FileNotFoundError naming ~/.jarvis -> ~/.friday."""
        from pathlib import Path
        (Path.home() / ".jarvis").mkdir(parents=True, exist_ok=True)

        with pytest.raises(FileNotFoundError, match=r"\.jarvis.*\.friday"):
            OAuthFlowHelper(
                oauth_client_config_path=str(tmp_path / "oauth.json"),
                credentials_cache_path=str(tmp_path / "creds.json"),
            )

    def test_oauth_flow_uses_readonly_scope_constant(self):
        """OAuthFlowHelper defaults to strictly read-only Gmail scope."""
        assert OAuthFlowHelper.GMAIL_READONLY_SCOPE == [
            "https://www.googleapis.com/auth/gmail.readonly"
        ]

    def test_authenticate_requests_readonly_scope_only(self):
        """GmailService.authenticate passes gmail.readonly scope to OAuthFlowHelper."""
        settings = Settings(
            gmail_enabled=True,
            gmail_oauth_client_config="~/.friday/oauth_client_config.json",
            gmail_credentials_path="~/.friday/gmail_credentials.json",
        )
        service = GmailService(settings)

        with patch("friday.services.provider.gmail_service.os.path.exists", return_value=True):
            with patch("friday.services.provider.gmail_service.OAuthFlowHelper") as mock_helper_cls:
                with patch("friday.services.provider.gmail_service.build"):
                    service.authenticate()

        mock_helper_cls.assert_called_once()
        assert mock_helper_cls.call_args.kwargs["scopes"] == [
            "https://www.googleapis.com/auth/gmail.readonly"
        ]

    def test_mark_as_read_not_permitted_in_readonly_mode(self):
        """mark_as_read rejects write operations in read-only mode."""
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        service._authenticated = True
        service._service = MagicMock()

        with pytest.raises(ProviderError, match="not permitted in read-only mode"):
            service.mark_as_read("msg_123")

        service._service.users().messages().modify.assert_not_called()


class TestGmailServiceInputValidation:
    """Test input validation for list_emails."""

    @pytest.fixture
    def service(self):
        """Create service with mocked authentication."""
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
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
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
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
        with patch("friday.services.provider.oauth_flow.OAuthFlowHelper"):
            with patch("friday.services.provider.gmail_service.build"):
                settings = Settings(
                    gmail_enabled=True,
                    gmail_oauth_client_config="~/.friday/oauth_client_config.json",
                    gmail_credentials_path="~/.friday/gmail_credentials.json",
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


class TestGmailHttpErrorHandling:
    """Verify HTTP error status codes are handled without TypeError."""

    @pytest.fixture
    def service(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        service._authenticated = True
        service._service = MagicMock()
        return service

    def test_list_emails_401_without_invalid_credentials_text_raises_auth_error(self, service):
        """401 status raises AuthenticationError instead of TypeError on int status."""
        mock_resp = MagicMock()
        mock_resp.status = 401
        mock_resp.reason = "Unauthorized"
        service._service.users().messages().list().execute.side_effect = HttpError(
            resp=mock_resp,
            content=b'{"error": {"message": "Unauthorized"}}',
        )

        with pytest.raises(AuthenticationError, match="authentication failed"):
            service.list_emails(limit=1)

    def test_list_emails_500_raises_gmail_api_provider_error(self, service):
        """Non-401 HttpError raises Gmail API ProviderError instead of TypeError."""
        mock_resp = MagicMock()
        mock_resp.status = 500
        mock_resp.reason = "Internal Server Error"
        service._service.users().messages().list().execute.side_effect = HttpError(
            resp=mock_resp,
            content=b'{"error": {"message": "Backend Error"}}',
        )

        with pytest.raises(ProviderError, match="Gmail API error:"):
            service.list_emails(limit=1)


class TestTimestampNormalization:
    """Verify RFC 2822 and fallback timestamps normalize to aware UTC ISO strings."""

    @pytest.fixture
    def service(self):
        settings = Settings(gmail_enabled=True)
        return GmailService(settings)

    def test_parse_timestamp_naive_rfc2822_treated_as_utc(self, service):
        result = service._parse_timestamp("Sat, 15 Aug 2026 10:30:00")
        assert result == "2026-08-15T10:30:00+00:00"

    def test_parse_timestamp_offset_rfc2822_converted_to_utc(self, service):
        result = service._parse_timestamp("Sat, 15 Aug 2026 16:00:00 +0530")
        assert result == "2026-08-15T10:30:00+00:00"

    def test_parse_timestamp_empty_or_invalid_returns_utc_aware_iso(self, service):
        from datetime import datetime, timedelta

        for raw in ("", "not-a-date"):
            parsed = datetime.fromisoformat(service._parse_timestamp(raw))
            assert parsed.tzinfo is not None
            assert parsed.utcoffset() == timedelta(0)


class TestHttpTimeoutsAndRetries:
    """Verify timeout wiring, num_retries=3 on Gmail calls, and refresh retry policy."""

    def test_authenticate_builds_gmail_client_with_15s_timeout_http(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        mock_creds = MagicMock()

        with patch("friday.services.provider.gmail_service.os.path.exists", return_value=True):
            with patch("friday.services.provider.gmail_service.OAuthFlowHelper") as mock_helper_cls:
                mock_helper_cls.return_value.get_credentials.return_value = mock_creds
                with patch("friday.services.provider.gmail_service.httplib2.Http") as mock_http_cls:
                    with patch("friday.services.provider.gmail_service.AuthorizedHttp") as mock_authed_cls:
                        with patch("friday.services.provider.gmail_service.build") as mock_build:
                            service.authenticate()

        mock_http_cls.assert_called_once_with(timeout=15)
        mock_authed_cls.assert_called_once_with(mock_creds, http=mock_http_cls.return_value)
        assert mock_build.call_args.kwargs["http"] is mock_authed_cls.return_value
        assert "credentials" not in mock_build.call_args.kwargs

    def test_gmail_api_calls_pass_num_retries_3(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        service._authenticated = True
        service._service = MagicMock()

        list_exec = service._service.users().messages().list().execute
        get_exec = service._service.users().messages().get().execute
        list_exec.return_value = {"messages": [{"id": "msg_1"}]}
        get_exec.return_value = {
            "id": "msg_1",
            "threadId": "t_1",
            "labelIds": [],
            "snippet": "",
            "payload": {"headers": []},
        }

        service.list_emails(limit=1)

        list_exec.assert_called_once_with(num_retries=3)
        get_exec.assert_called_once_with(num_retries=3)

    def test_timeout_request_caps_and_defaults_timeout_to_15s(self):
        from friday.services.provider.http_retry import TimeoutRequest

        req = TimeoutRequest()
        with patch("google.auth.transport.requests.Request.__call__", return_value="ok") as mock_super:
            req("https://example.com")
            assert mock_super.call_args.kwargs["timeout"] == 15

            req("https://example.com", timeout=120)
            assert mock_super.call_args.kwargs["timeout"] == 15

            req("https://example.com", timeout=5)
            assert mock_super.call_args.kwargs["timeout"] == 5

    @pytest.mark.parametrize("status", [429, 500, 502, 503, 504])
    def test_retry_refresh_retries_transient_http_statuses_with_backoff(self, status):
        from friday.services.provider.http_retry import retry_refresh

        mock_resp = MagicMock()
        mock_resp.status = status
        mock_resp.reason = "Error"
        err = HttpError(resp=mock_resp, content=b'{"error": {"message": "transient"}}')

        attempts = 0
        sleeps = []

        def op():
            nonlocal attempts
            attempts += 1
            if attempts < 4:
                raise err
            return "ok"

        assert retry_refresh(op, sleep=sleeps.append) == "ok"
        assert attempts == 4
        assert sleeps == [0.5, 1.0, 2.0]

    @pytest.mark.parametrize("reason", ["rateLimitExceeded", "userRateLimitExceeded"])
    def test_retry_refresh_retries_403_only_for_rate_limit_reasons(self, reason):
        from friday.services.provider.http_retry import retry_refresh

        mock_resp = MagicMock()
        mock_resp.status = 403
        mock_resp.reason = "Forbidden"
        content = f'{{"error": {{"errors": [{{"reason": "{reason}"}}]}}}}'.encode("utf-8")
        err = HttpError(resp=mock_resp, content=content)

        attempts = 0
        sleeps = []

        def op():
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise err
            return "ok"

        assert retry_refresh(op, sleep=sleeps.append) == "ok"
        assert attempts == 2
        assert sleeps == [0.5]

    @pytest.mark.parametrize(
        ("status", "content"),
        [
            (400, b'{"error": {"message": "Bad Request"}}'),
            (401, b'{"error": {"message": "Unauthorized"}}'),
            (404, b'{"error": {"message": "Not Found"}}'),
            (403, b'{"error": {"errors": [{"reason": "insufficientPermissions"}]}}'),
            (403, b'{"error": {"errors": [{"reason": "forbidden"}]}}'),
            (403, b""),
        ],
    )
    def test_retry_refresh_never_retries_non_retryable_4xx(self, status, content):
        from friday.services.provider.http_retry import retry_refresh

        mock_resp = MagicMock()
        mock_resp.status = status
        mock_resp.reason = "Error"
        err = HttpError(resp=mock_resp, content=content)

        attempts = 0
        sleeps = []

        def op():
            nonlocal attempts
            attempts += 1
            raise err

        with pytest.raises(HttpError):
            retry_refresh(op, sleep=sleeps.append)
        assert attempts == 1
        assert sleeps == []

    def test_retry_refresh_retries_network_and_retryable_refresh_error_then_exhausts(self):
        from google.auth.exceptions import RefreshError, TransportError
        from friday.services.provider.http_retry import retry_refresh

        for exc in (
            TransportError("net down"),
            TimeoutError("timed out"),
            RefreshError("server_error", retryable=True),
        ):
            attempts = 0
            sleeps = []

            def op(err=exc):
                nonlocal attempts
                attempts += 1
                raise err

            with pytest.raises(type(exc)):
                retry_refresh(op, sleep=sleeps.append)
            assert attempts == 4
            assert sleeps == [0.5, 1.0, 2.0]

    def test_retry_refresh_does_not_retry_non_retryable_refresh_error_or_file_not_found(self):
        from google.auth.exceptions import RefreshError
        from friday.services.provider.http_retry import retry_refresh

        for exc in (
            RefreshError("invalid_grant", retryable=False),
            FileNotFoundError("missing"),
        ):
            attempts = 0

            def op(err=exc):
                nonlocal attempts
                attempts += 1
                raise err

            with pytest.raises(type(exc)):
                retry_refresh(op, sleep=lambda _: None)
            assert attempts == 1


class TestOAuthTokenPersistenceAndRefreshErrors:
    """Verify refreshed token persistence, permissions, icacls fallback, and auth errors."""

    def _make_helper(self, tmp_path, cache_name="creds.json"):
        oauth_cfg = tmp_path / "oauth_client.json"
        oauth_cfg.write_text('{"installed": {}}', encoding="utf-8")
        cache_path = tmp_path / cache_name
        return OAuthFlowHelper(
            oauth_client_config_path=str(oauth_cfg),
            credentials_cache_path=str(cache_path),
        ), cache_path

    def test_refreshed_credentials_persisted_atomically_to_cache_file(self, tmp_path):
        helper, cache_path = self._make_helper(tmp_path)
        cache_path.write_text('{"old": true}', encoding="utf-8")

        creds = MagicMock()
        creds.valid = False
        creds.expired = True
        creds.refresh_token = "rt_fake"
        creds.to_json.return_value = '{"token": "new_fake_access_token", "refresh_token": "rt_fake"}'

        with patch("friday.services.provider.oauth_flow.Credentials.from_authorized_user_file", return_value=creds):
            with patch("friday.services.provider.oauth_flow.os.replace", wraps=__import__("os").replace) as mock_replace:
                with patch.object(helper, "_run_authorization_flow") as mock_browser:
                    result = helper.get_credentials()

        assert result is creds
        creds.refresh.assert_called_once()
        mock_browser.assert_not_called()
        mock_replace.assert_called_once()
        assert cache_path.read_text(encoding="utf-8") == '{"token": "new_fake_access_token", "refresh_token": "rt_fake"}'

    def test_save_credentials_posix_sets_0600_and_cleans_temp_on_error(self, tmp_path):
        helper, cache_path = self._make_helper(tmp_path)
        creds = MagicMock()
        creds.to_json.return_value = '{"token": "fake"}'

        with patch("friday.services.provider.oauth_flow.os.name", "posix"):
            with patch("friday.services.provider.oauth_flow.os.chmod") as mock_chmod:
                helper._save_credentials(creds)

        mock_chmod.assert_called_once()
        assert mock_chmod.call_args.args[1] == 0o600
        assert cache_path.read_text(encoding="utf-8") == '{"token": "fake"}'

        with patch("friday.services.provider.oauth_flow.os.replace", side_effect=OSError("disk full")):
            with pytest.raises(OSError, match="disk full"):
                helper._save_credentials(creds)
        assert list(tmp_path.glob(".*.tmp")) == []

    def test_windows_icacls_failure_warns_without_paths_or_secrets_and_continues(
        self, tmp_path, caplog
    ):
        import logging
        import subprocess

        helper, cache_path = self._make_helper(tmp_path)
        secret_value = "SUPER_SECRET_REFRESH_TOKEN_123"
        payload = f'{{"refresh_token": "{secret_value}"}}'
        creds = MagicMock()
        creds.to_json.return_value = payload

        scenarios = [
            patch("friday.services.provider.oauth_flow.shutil.which", return_value=None),
            patch(
                "friday.services.provider.oauth_flow.subprocess.run",
                return_value=subprocess.CompletedProcess(args=[], returncode=1, stdout=str(cache_path), stderr=secret_value),
            ),
            patch(
                "friday.services.provider.oauth_flow.subprocess.run",
                side_effect=OSError(f"failed on {cache_path}"),
            ),
            patch(
                "friday.services.provider.oauth_flow.subprocess.run",
                side_effect=subprocess.TimeoutExpired(cmd="icacls", timeout=10),
            ),
        ]

        for ctx in scenarios:
            caplog.clear()
            with caplog.at_level(logging.WARNING, logger="friday.services.provider.oauth_flow"):
                with patch("friday.services.provider.oauth_flow.os.name", "nt"):
                    with patch("friday.services.provider.oauth_flow.shutil.which", return_value="icacls.exe"):
                        with ctx:
                            helper._save_credentials(creds)

            assert cache_path.read_text(encoding="utf-8") == payload
            assert "Unable to restrict credential cache file permissions" in caplog.text
            assert str(tmp_path) not in caplog.text
            assert cache_path.name not in caplog.text
            assert secret_value not in caplog.text

    def test_revoked_refresh_token_raises_auth_error_without_browser_or_secret_leak(self, tmp_path):
        from google.auth.exceptions import RefreshError

        helper, cache_path = self._make_helper(tmp_path)
        cache_path.write_text('{"old": true}', encoding="utf-8")
        secret_value = "LEAK_TEST_TOKEN_XYZ"

        creds = MagicMock()
        creds.valid = False
        creds.expired = True
        creds.refresh_token = secret_value
        creds.refresh.side_effect = RefreshError(f"invalid_grant token={secret_value}", retryable=False)

        with patch("friday.services.provider.oauth_flow.Credentials.from_authorized_user_file", return_value=creds):
            with patch.object(helper, "_run_authorization_flow") as mock_browser:
                with pytest.raises(AuthenticationError, match="re-authenticate") as exc_info:
                    helper.get_credentials()

        mock_browser.assert_not_called()
        assert secret_value not in str(exc_info.value)

    def test_missing_refresh_token_raises_auth_error_without_browser(self, tmp_path):
        helper, cache_path = self._make_helper(tmp_path)
        cache_path.write_text('{"old": true}', encoding="utf-8")

        creds = MagicMock()
        creds.valid = False
        creds.expired = True
        creds.refresh_token = None

        with patch("friday.services.provider.oauth_flow.Credentials.from_authorized_user_file", return_value=creds):
            with patch.object(helper, "_run_authorization_flow") as mock_browser:
                with pytest.raises(AuthenticationError, match="re-authenticate"):
                    helper.get_credentials()

        mock_browser.assert_not_called()

    def test_transient_refresh_failure_propagates_without_browser(self, tmp_path):
        from google.auth.exceptions import RefreshError, TransportError

        helper, cache_path = self._make_helper(tmp_path)
        cache_path.write_text('{"old": true}', encoding="utf-8")

        creds = MagicMock()
        creds.valid = False
        creds.expired = True
        creds.refresh_token = "rt_fake"
        creds.refresh.side_effect = TransportError("network unreachable")

        with patch("friday.services.provider.oauth_flow.Credentials.from_authorized_user_file", return_value=creds):
            with patch("friday.services.provider.http_retry.time.sleep"):
                with patch.object(helper, "_run_authorization_flow") as mock_browser:
                    with pytest.raises(TransportError, match="network unreachable"):
                        helper.get_credentials()
        mock_browser.assert_not_called()
        assert creds.refresh.call_count == 4

        creds.refresh.reset_mock()
        creds.refresh.side_effect = RefreshError("temporarily_unavailable", retryable=True)
        with patch("friday.services.provider.oauth_flow.Credentials.from_authorized_user_file", return_value=creds):
            with patch("friday.services.provider.http_retry.time.sleep"):
                with patch.object(helper, "_run_authorization_flow") as mock_browser:
                    with pytest.raises(ProviderError, match="transient error"):
                        helper.get_credentials()
        mock_browser.assert_not_called()
        assert creds.refresh.call_count == 4

    def test_gmail_service_authenticate_reraises_reauthenticate_unwrapped(self):
        settings = Settings(gmail_enabled=True)
        service = GmailService(settings)
        msg = "Google OAuth refresh token is expired or revoked. Please re-authenticate."

        with patch("friday.services.provider.gmail_service.os.path.exists", return_value=True):
            with patch("friday.services.provider.gmail_service.OAuthFlowHelper") as mock_helper_cls:
                mock_helper_cls.return_value.get_credentials.side_effect = AuthenticationError(msg)
                with pytest.raises(AuthenticationError) as exc_info:
                    service.authenticate()

        assert str(exc_info.value) == msg

    def test_separate_oauth_helpers_keep_account_tokens_isolated(self, tmp_path):
        personal_helper, personal_path = self._make_helper(tmp_path, "personal.json")
        college_helper, college_path = self._make_helper(tmp_path, "college.json")

        personal_creds = MagicMock()
        personal_creds.to_json.return_value = '{"account": "personal"}'
        college_creds = MagicMock()
        college_creds.to_json.return_value = '{"account": "college"}'

        personal_helper._save_credentials(personal_creds)
        college_helper._save_credentials(college_creds)

        assert personal_path.read_text(encoding="utf-8") == '{"account": "personal"}'
        assert college_path.read_text(encoding="utf-8") == '{"account": "college"}'
