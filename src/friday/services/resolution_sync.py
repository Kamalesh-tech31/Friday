from __future__ import annotations

import logging
from typing import Protocol

from friday.schemas.sync_result import SyncResult

logger = logging.getLogger(__name__)


class GmailResolutionProvider(Protocol):
    """Narrow provider contract for Gmail resolution sync."""

    def mark_as_read(self, email_id: str) -> SyncResult:
        ...


class ResolutionSyncService:
    """One-way resolution sync boundary for user-approved workflow state changes.

    In read-only mode, sync is a logged no-op that performs no Gmail modifications.
    """

    def __init__(self, provider: GmailResolutionProvider):
        self.provider = provider

    def sync_resolved(self, email_id: str) -> SyncResult:
        """Skip provider-side mutation because Gmail integration is read-only."""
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

        logger.info(
            "Gmail resolution sync skipped (read-only mode) for email_id=%s.",
            normalized_id,
        )
        return SyncResult(
            success=False,
            provider="gmail",
            email_id=normalized_id,
            action="mark_as_read",
            error_code="read_only_mode",
            message="Gmail resolution sync skipped: read-only mode.",
        )
