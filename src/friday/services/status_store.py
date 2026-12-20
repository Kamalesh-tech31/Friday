from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from friday.schemas.deadline import ensure_utc
from friday.schemas.email_status import EmailStatus


class StatusStore(ABC):
    """Abstract persistence contract for email lifecycle tracking."""

    @abstractmethod
    def get(self, email_id: str) -> Optional[EmailStatus]:
        """Return the current tracked status for an email, or None if never seen."""

    @abstractmethod
    def upsert(
        self,
        email_id: str,
        current_status: str,
        first_seen_at: datetime,
        baseline_priority: Optional[str],
        now: datetime,
    ) -> EmailStatus:
        """Create a new status entry or update an existing one."""

    @abstractmethod
    def mark_resolved(self, email_id: str, resolved_at: datetime) -> Optional[EmailStatus]:
        """Mark an email as resolved."""

    @abstractmethod
    def get_all_statuses(self) -> dict[str, EmailStatus]:
        """Return a snapshot of all tracked statuses."""


class InMemoryStatusStore(StatusStore):
    """Development/test-only in-memory implementation.

    This store is intentionally not durable across process restarts.
    It is suitable for local development and tests, not long-lived production state.
    """

    def __init__(self):
        self._cache: dict[str, EmailStatus] = {}

    def get(self, email_id: str) -> Optional[EmailStatus]:
        return self._cache.get(email_id)

    def upsert(
        self,
        email_id: str,
        current_status: str,
        first_seen_at: datetime,
        baseline_priority: Optional[str],
        now: datetime,
    ) -> EmailStatus:
        first_seen_at_utc = ensure_utc(first_seen_at)
        now_utc = ensure_utc(now)
        existing = self._cache.get(email_id)

        if existing is None:
            status = EmailStatus(
                email_id=email_id,
                status=current_status,
                first_seen_at=first_seen_at_utc,
                last_seen_at=now_utc,
                seen_count=1,
                baseline_priority_at_creation=baseline_priority,
            )
            self._cache[email_id] = status
            return status

        existing.status = current_status
        existing.last_seen_at = now_utc
        existing.seen_count += 1
        if existing.baseline_priority_at_creation is None:
            existing.baseline_priority_at_creation = baseline_priority
        return existing

    def mark_resolved(self, email_id: str, resolved_at: datetime) -> Optional[EmailStatus]:
        existing = self._cache.get(email_id)
        if existing is None:
            return None

        resolved_at_utc = ensure_utc(resolved_at)
        existing.status = "RESOLVED"
        existing.resolved_at = resolved_at_utc
        existing.last_seen_at = resolved_at_utc
        return existing

    def get_all_statuses(self) -> dict[str, EmailStatus]:
        return dict(self._cache)
