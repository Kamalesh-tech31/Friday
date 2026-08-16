"""
Step 1 Hard Noise Filter for email priority classification.

Deterministic classification: if email matches any hard noise signal,
classify as LOW + COUNT_ONLY and stop further evaluation.

Hard signals:
1. has_unsubscribe_link == True
2. is_bulk_platform == True
3. Cold/mass marketing with no direct user ask (conservative heuristic)

No Step 2/3/4 logic.
"""

import re
from typing import Optional

from jarvis.schemas.email import Email


class NoiseFilterResult:
    """Result of noise filter classification."""

    def __init__(self, matched: bool, priority: Optional[str] = None, display_mode: Optional[str] = None):
        self.matched = matched
        self.priority = priority  # "LOW" if matched, else None
        self.display_mode = display_mode  # "COUNT_ONLY" if matched, else None


class NoiseFilter:
    """
    Step 1: Hard noise filter.

    Checks for unsubscribe links, bulk platforms, and cold/mass marketing.
    If any signal matches, classifies as LOW + COUNT_ONLY and stops.
    """

    def classify(self, email: Email) -> NoiseFilterResult:
        """
        Classify email as noise or not.

        Args:
            email: Normalized email with detection fields populated

        Returns:
            NoiseFilterResult with matched flag and priority/display_mode if matched
        """

        # Hard signal 1: Unsubscribe link
        if email.has_unsubscribe_link is True:
            return NoiseFilterResult(matched=True, priority="LOW", display_mode="COUNT_ONLY")

        # Hard signal 2: Bulk platform
        if email.is_bulk_platform is True:
            return NoiseFilterResult(matched=True, priority="LOW", display_mode="COUNT_ONLY")

        # Heuristic: Cold/mass marketing (conservative)
        if self._is_cold_mass_marketing(email):
            return NoiseFilterResult(matched=True, priority="LOW", display_mode="COUNT_ONLY")

        # Not noise: continue to next step
        return NoiseFilterResult(matched=False)

    def _is_cold_mass_marketing(self, email: Email) -> bool:
        """
        Conservative detection of cold/mass marketing emails.

        Returns True only if multiple signals suggest impersonal mass marketing
        with no direct specific ask of the user.

        False positives (marking genuine emails as noise) are worse than
        false negatives (leaving marketing-like emails at MEDIUM priority).

        Single weak signals are insufficient:
        - "urgent" or "deadline" alone -> NOT noise
        - generic greeting alone -> NOT noise
        - unknown sender alone -> NOT noise
        - marketing-like language alone -> NOT noise

        Require multiple supporting signals.
        """
        combined = f"{email.subject} {email.body_text}".lower()

        # Check for personalization (strong signal that it's NOT pure mass marketing)
        # Exclude generic placeholders like Dear User, Dear Customer, Dear Friend, etc.
        generic_terms = r"(user|customer|friend|valued|client|visitor|subscriber|member)"
        has_recipient_name = bool(
            re.search(r"\bDear\s+[A-Z][a-z]+", email.body_text) 
            and not re.search(rf"\bDear\s+{generic_terms}", email.body_text, re.IGNORECASE)
        )
        # Personal context: actual references to the recipient's work/domain
        # NOT generic "for you" marketing phrases
        has_personal_context = bool(
            re.search(r"\b(your (project|assignment|team|class|course|department|work|company|organization|code))\b", combined)
        )

        # If there's a direct, personalized ask, it's not pure mass marketing
        has_direct_ask = bool(
            re.search(
                r"\b(please (submit|complete|fill|reply|confirm|review|approve|sign)|"
                r"action (required|needed)|your input needed|request for your|feedback requested)\b",
                combined,
                re.IGNORECASE,
            )
        )

        if has_direct_ask and has_personal_context:
            return False

        # Count signals for mass marketing detection
        generic_greeting_count = len(
            re.findall(r"\b(dear (user|customer|friend|valued))\b", combined)
        )
        generic_closing_count = len(
            re.findall(r"\b(regards|sincerely|best wishes|thank you)\b", combined)
        )
        marketing_keywords_count = len(
            re.findall(
                r"\b(offer|deal|discount|shop|buy|limited.time|don't miss|exclusive|special|promotion|amazing)\b",
                combined,
            )
        )

        # Conservative rule for mass marketing:
        # Require (generic greeting OR generic closing) AND marketing keywords
        # AND no personalization AND no direct ask
        has_generic_greeting_or_closing = generic_greeting_count > 0 or generic_closing_count > 0
        has_marketing_signals = marketing_keywords_count >= 2

        is_likely_cold_generic = (
            has_generic_greeting_or_closing 
            and has_marketing_signals 
            and not has_recipient_name 
            and not has_personal_context
        )

        return is_likely_cold_generic
