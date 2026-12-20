from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Sequence

from friday.schemas.deadline import ensure_utc
from friday.schemas.email import Email

UTC_MAX = datetime.max.replace(tzinfo=timezone.utc)


class EmailRankingService:
    """Deterministic final delivery ranking for already-classified emails.

    This service does not recalculate priority or override classification. It only
    applies the final dashboard ordering rules for the existing metadata.
    """

    PRIORITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2}

    def _deadline_sort_value(self, email: Email):
        deadline = getattr(email, "deadline_info", None)
        if deadline is not None and getattr(deadline, "detected", False):
            deadline_at = getattr(deadline, "deadline_at", None)
            if deadline_at is not None:
                return ensure_utc(deadline_at)
        return UTC_MAX

    def _is_low_count_only(self, email: Email) -> bool:
        priority = (getattr(email, "final_priority", None) or "").upper()
        display_mode = getattr(email, "display_mode", None)
        return priority == "LOW" and display_mode == "COUNT_ONLY"

    def _is_rankable(self, email: Email) -> bool:
        priority = (getattr(email, "final_priority", None) or "").upper()
        if priority not in {"CRITICAL", "HIGH", "MEDIUM"}:
            return False
        if getattr(email, "display_mode", None) == "COUNT_ONLY":
            return False
        return True

    def _sort_key(self, email: Email):
        priority = (getattr(email, "final_priority", None) or "").upper()
        return (
            self.PRIORITY_ORDER.get(priority, 99),
            0 if self._has_detected_deadline(email) else 1,
            self._deadline_sort_value(email),
            getattr(email, "email_id", ""),
        )

    def _has_detected_deadline(self, email: Email) -> bool:
        deadline = getattr(email, "deadline_info", None)
        return bool(deadline is not None and getattr(deadline, "detected", False) and getattr(deadline, "deadline_at", None) is not None)

    def rank_for_delivery(self, emails: Sequence[Email], max_display: int = 10) -> tuple[list[Email], int]:
        """Return the top-ranked individual emails plus the count of LOW/COUNT_ONLY items.

        The ranking is deterministic and uses only the already-classified metadata on each
        Email object. It never recalculates priority or classification.
        """
        eligible = [email for email in emails if self._is_rankable(email)]
        low_count = sum(1 for email in emails if self._is_low_count_only(email))

        eligible.sort(key=self._sort_key)
        return eligible[:max_display], low_count

    def rank(self, emails: Sequence[Any]) -> list[Any]:
        """Backward-compatible wrapper: preserve input when metadata is not yet classified."""
        if not emails:
            return []
        if not all(isinstance(email, Email) for email in emails):
            return list(emails)
        ranked, _ = self.rank_for_delivery(emails)
        return ranked

    def top_n(self, emails: Sequence[Any], limit: int = 10) -> list[Any]:
        """Backward-compatible wrapper returning the first N ranked emails when available."""
        if not emails:
            return []
        if not all(isinstance(email, Email) for email in emails):
            return list(emails[:limit])
        ranked, _ = self.rank_for_delivery(emails, max_display=limit)
        return ranked
