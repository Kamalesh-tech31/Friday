from __future__ import annotations

from typing import Any, Sequence


class EmailRankingService:
    """Interface placeholder for future final email ordering logic.

    Phase 5B only establishes the architecture contract and types required by the
    rest of the system. Ranking logic is intentionally not implemented yet.
    """

    def rank(self, emails: Sequence[Any]) -> list[Any]:
        """Placeholder for future deterministic ranking behavior."""
        return list(emails)

    def top_n(self, emails: Sequence[Any], limit: int = 10) -> list[Any]:
        """Placeholder for future top-N ranking behavior."""
        return list(emails[:limit])
