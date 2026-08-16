from __future__ import annotations

from typing import Protocol

from jarvis.schemas.sync_result import SyncResult


class GmailResolutionProvider(Protocol):
    """Narrow provider contract for Gmail resolution sync."""

    def mark_as_read(self, email_id: str) -> SyncResult:
        ...


class ResolutionSyncService:
    """One-way resolution sync boundary for user-approved workflow state changes.

    This service is intentionally narrow: it accepts an already-approved resolution event
    and delegates to the provider boundary. It does not perform classification, ranking,
    or status inference.
    """

    def __init__(self, provider: GmailResolutionProvider):
        self.provider = provider

    def sync_resolved(self, email_id: str) -> SyncResult:
        """Push a user-approved RESOLVED state to the provider side as read-state cleanup."""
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

        return self.provider.mark_as_read(normalized_id)
