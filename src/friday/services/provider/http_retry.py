"""
Retry and timeout helpers for Google OAuth credential refreshes.

Gmail API calls use ``request.execute(num_retries=3)`` directly rather than
this retry loop; this module provides the shared 15s timeout constant,
``TimeoutRequest``, and ``retry_refresh`` for ``creds.refresh()``.
"""

from __future__ import annotations

import errno
import json
import socket
import ssl
import time
from typing import Any, Callable, Optional, TypeVar

from google.auth.exceptions import RefreshError, TransportError
from google.auth.transport.requests import Request
from googleapiclient.errors import HttpError

T = TypeVar("T")

HTTP_TIMEOUT_SECONDS = 15
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_BASE = 0.5
DEFAULT_BACKOFF_CAP = 4.0

RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
RETRYABLE_403_REASONS = frozenset({"rateLimitExceeded", "userRateLimitExceeded"})
RETRYABLE_SOCKET_ERRNOS = frozenset(
    {
        "WSAETIMEDOUT",
        "ETIMEDOUT",
        "EPIPE",
        "ECONNABORTED",
        "ECONNREFUSED",
        "ECONNRESET",
    }
)


def extract_http_error_reason(content: Any) -> Optional[str]:
    """Extract a Google API error reason from JSON error content if present."""
    if not content:
        return None

    try:
        raw = content.decode("utf-8") if isinstance(content, (bytes, bytearray)) else content
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (UnicodeDecodeError, ValueError, TypeError):
        return None

    try:
        if isinstance(data, dict):
            error = data.get("error")
            if isinstance(error, dict):
                errors = error.get("errors")
                if isinstance(errors, list) and errors and isinstance(errors[0], dict):
                    reason = errors[0].get("reason")
                    return reason if isinstance(reason, str) else None
                status = error.get("status")
                if isinstance(status, str):
                    return status
        elif isinstance(data, list) and data and isinstance(data[0], dict):
            errors = data[0].get("error", {}).get("errors")
            if isinstance(errors, list) and errors and isinstance(errors[0], dict):
                reason = errors[0].get("reason")
                return reason if isinstance(reason, str) else None
            if isinstance(errors, dict):
                reason = errors.get("reason")
                return reason if isinstance(reason, str) else None
    except (AttributeError, KeyError, IndexError, TypeError):
        return None

    return None


def is_retryable_error(exc: BaseException) -> bool:
    """Return True only for transient network/timeout/5xx/429 or rate-limit 403 errors."""
    if isinstance(exc, RefreshError):
        return bool(getattr(exc, "retryable", False))

    status = getattr(getattr(exc, "resp", None), "status", None)
    if isinstance(exc, HttpError) or isinstance(status, int):
        if status in RETRYABLE_STATUS_CODES:
            return True
        if status == 403:
            reason = extract_http_error_reason(getattr(exc, "content", None))
            return reason in RETRYABLE_403_REASONS
        return False

    if isinstance(exc, (TransportError, TimeoutError, ConnectionError, ssl.SSLError, socket.timeout)):
        return True

    if isinstance(exc, OSError):
        return errno.errorcode.get(exc.errno) in RETRYABLE_SOCKET_ERRNOS

    return False


class TimeoutRequest(Request):
    """google.auth Requests transport enforcing a bounded timeout."""

    def __init__(self, session: Any = None, timeout: float = HTTP_TIMEOUT_SECONDS):
        super().__init__(session=session)
        self.timeout = timeout

    def __call__(
        self,
        url: str,
        method: str = "GET",
        body: Any = None,
        headers: Any = None,
        timeout: Optional[float] = None,
        **kwargs: Any,
    ) -> Any:
        effective_timeout = self.timeout if timeout is None else min(timeout, self.timeout)
        return super().__call__(
            url,
            method=method,
            body=body,
            headers=headers,
            timeout=effective_timeout,
            **kwargs,
        )


def retry_refresh(
    operation: Callable[[], T],
    *,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_base: float = DEFAULT_BACKOFF_BASE,
    backoff_cap: float = DEFAULT_BACKOFF_CAP,
    sleep: Optional[Callable[[float], None]] = None,
) -> T:
    """Retry a credential refresh callable with bounded exponential backoff."""
    sleep_fn = time.sleep if sleep is None else sleep
    for attempt in range(max_retries + 1):
        try:
            return operation()
        except Exception as exc:
            if not is_retryable_error(exc) or attempt == max_retries:
                raise
            delay = min(backoff_base * (2**attempt), backoff_cap)
            sleep_fn(delay)
    raise AssertionError("Unreachable")
