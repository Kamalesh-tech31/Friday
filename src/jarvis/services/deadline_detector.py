from __future__ import annotations

from datetime import datetime
from typing import Optional

from jarvis.schemas.deadline import DeadlineInfo, PriorityContext


class DeadlineDetector:
    """Interface placeholder for future deterministic deadline detection.

    Phase 5B only establishes the architecture contract and types required by the
    rest of the system. Detection logic is intentionally not implemented yet.
    """

    def detect(
        self,
        subject: str,
        body_text: str,
        context: PriorityContext,
    ) -> DeadlineInfo:
        """Placeholder; detection logic is deferred to a later phase."""
        return DeadlineInfo(detected=False)

    def detect_in_window(
        self,
        window: str,
        now: datetime,
    ) -> Optional[datetime]:
        """Placeholder for future deadline parsing behavior."""
        return None
