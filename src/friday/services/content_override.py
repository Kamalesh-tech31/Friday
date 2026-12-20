"""
Phase 5E: Content Override for email priority classification.

Step 3 applies content-based rules after noise filtering and baseline assignment.

Three content-based rules:
1. Low-stakes demotion: feedback forms, surveys, recaps → LOW + COUNT_ONLY
2. Action-required promotion: strong keywords + nearby date/time
3. Baseline preservation: no override leaves baseline_priority unchanged

Precedence:
- Low-stakes demotion (3A) wins over action-required promotion (3B)
- Action-required promotion (3B) can override baseline
- Baseline is preserved if no override applies
"""

import re
from typing import Optional

from friday.schemas.deadline import DeadlineInfo, PriorityContext, ensure_utc
from friday.schemas.email import Email
from friday.services.deadline_detector import DeadlineDetector


class ContentOverrideResult:
    """Result of content override classification."""

    def __init__(
        self,
        priority: Optional[str],
        display_mode: Optional[str] = None,
        override_reason: Optional[str] = None,
    ):
        self.priority = priority  # "CRITICAL", "HIGH", "MEDIUM", "LOW", or None
        self.display_mode = display_mode  # "COUNT_ONLY" for LOW, None otherwise
        self.override_reason = override_reason  # Why override was applied


class ContentOverride:
    """
    Step 3: Content-based priority overrides.

    Applies after Step 1 (noise filter) and Step 2 (sender baseline).

    Rules in precedence order:
    1. Low-stakes demotion (feedback form, survey, recap, etc.) → LOW + COUNT_ONLY
    2. Action-required + deadline promotion → CRITICAL (<=48h) or HIGH (>48h)
    3. No override → return None (use baseline_priority)
    """

    # Low-stakes patterns that demote to LOW regardless of other signals
    LOW_STAKES_PATTERNS = [
        r"\bfeedback\s+form",
        r"\bsurvey",
        r"\brecap",
        r"\boffice\s+hours\s+notes",
        r"\bweek\s+\d+\s+feedback",
        r"\bhow\s+did\s+we\s+do",
    ]

    def __init__(self, deadline_detector: Optional[DeadlineDetector] = None):
        self.deadline_detector = deadline_detector or DeadlineDetector()

    def classify(
        self,
        email: Email,
        baseline_priority: str,
        context: PriorityContext,
    ) -> ContentOverrideResult:
        """
        Apply content-based priority overrides.

        Args:
            email: Normalized email with subject and body_text
            baseline_priority: Priority from Step 2 (sender baseline)
            context: PriorityContext with now and timezone

        Returns:
            ContentOverrideResult with priority and override reason
            priority=None means no override (use baseline)
        """

        # Rule 3A: Low-stakes demotion (wins over action-required promotion)
        if self._is_low_stakes_content(email):
            return ContentOverrideResult(
                priority="LOW",
                display_mode="COUNT_ONLY",
                override_reason="low_stakes_content",
            )

        # Rule 3B: Action-required + deadline promotion
        deadline_info = self.deadline_detector.detect(
            email.subject, email.body_text, context
        )

        if deadline_info.detected:
            return self._classify_by_deadline(deadline_info, context)

        # No override: preserve baseline
        return ContentOverrideResult(priority=None)

    def _is_low_stakes_content(self, email: Email) -> bool:
        """
        Check if email matches any low-stakes content pattern.

        Matches against subject and body combined.
        Case-insensitive.
        """
        combined = f"{email.subject} {email.body_text}".lower()

        for pattern in self.LOW_STAKES_PATTERNS:
            if re.search(pattern, combined, re.IGNORECASE):
                return True

        return False

    def _classify_by_deadline(
        self, deadline_info: DeadlineInfo, context: PriorityContext
    ) -> ContentOverrideResult:
        """
        Classify priority based on deadline distance from now.

        <= 48 hours → CRITICAL
        > 48 hours → HIGH
        """
        if not deadline_info.deadline_at:
            return ContentOverrideResult(priority=None)

        hours_remaining = (
            ensure_utc(deadline_info.deadline_at) - ensure_utc(context.now)
        ).total_seconds() / 3600

        if hours_remaining <= 48:
            return ContentOverrideResult(
                priority="CRITICAL",
                override_reason=f"deadline_within_48h:{deadline_info.keyword}",
            )
        else:
            return ContentOverrideResult(
                priority="HIGH",
                override_reason=f"deadline_beyond_48h:{deadline_info.keyword}",
            )
