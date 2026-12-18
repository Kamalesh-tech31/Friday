"""
Email priority ranking service for Friday.

Assigns priority scores to emails based on deterministic signals.
Not an LLM-based system - purely rule-based analysis.
"""

import re
from typing import Any


class EmailPriorityService:
    """
    Deterministic email priority scorer.

    Analyzes email attributes (subject, sender, content) and assigns:
    - priority_score (0-100)
    - priority level (high/medium/low)
    - reasons (list of explanation strings)

    No external dependencies, no LLM, no network calls.
    """

    # Priority score thresholds
    HIGH_THRESHOLD = 70
    MEDIUM_THRESHOLD = 40
    LOW_THRESHOLD = 0

    # Signal patterns
    URGENT_PATTERNS = [
        r"\burgent\b",
        r"\basap\b",
        r"\bnow\b",
        r"\bimmediate",
        r"\bcritical\b",
        r"\bemergency\b",
        r"\b(expires?|deadline|hurry)\b",
    ]

    SECURITY_PATTERNS = [
        r"\bsecurity\b",
        r"\balert\b",
        r"\bverif",
        r"\bunusual activity\b",
        r"\bconfirm (your|identity)\b",
        r"\bchanged\b.*\bpassword",
        r"\bcompromised\b",
    ]

    ACTION_PATTERNS = [
        r"\breply\b",
        r"\brespond\b",
        r"\bapprove\b",
        r"\breview\b",
        r"\bconfirm\b",
        r"\bsign\b",
        r"\baction (required|needed)\b",
    ]

    WORK_PATTERNS = [
        r"\bmeeting\b",
        r"\bproject\b",
        r"\bassignment\b",
        r"\btask\b",
        r"\bdeadline\b",
        r"\breport\b",
        r"\bpresentation\b",
    ]

    NEWSLETTER_PATTERNS = [
        r"\bnewsletter\b",
        r"\bweekly digest\b",
        r"\bmonthly update\b",
    ]

    PROMOTIONAL_PATTERNS = [
        r"\bpromo\b",
        r"\bdiscount\b",
        r"\boffer\b",
        r"\bsale\b",
        r"\bshop\b",
        r"\bbuy now\b",
    ]

    def score_email(self, email: dict[str, Any]) -> dict[str, Any]:
        """
        Score and rank an email by priority.

        Args:
            email: Normalized email dictionary with fields:
                - subject
                - sender
                - snippet
                - body
                - timestamp
                - is_read

        Returns:
            Updated email dictionary with:
                - priority_score (0-100)
                - priority (high/medium/low)
                - priority_reasons (list of strings)
        """
        score = 0
        reasons = []

        # Extract relevant text
        subject = email.get("subject", "").lower()
        sender = email.get("sender", "").lower()
        snippet = email.get("snippet", "").lower()
        body = email.get("body", "").lower()
        is_read = email.get("is_read", False)

        combined_text = f"{subject} {snippet} {body}"

        # Unread emails get base boost
        if not is_read:
            score += 10
            reasons.append("Email is unread")

        # Check for urgent/immediate language
        urgent_matches = self._count_pattern_matches(combined_text, self.URGENT_PATTERNS)
        if urgent_matches > 0:
            score += 35
            reasons.append("Contains urgent language")

        # Check for security/authentication alerts
        security_matches = self._count_pattern_matches(combined_text, self.SECURITY_PATTERNS)
        if security_matches > 0:
            score += 40
            reasons.append("Security or authentication alert detected")

        # Check for action requests
        action_matches = self._count_pattern_matches(combined_text, self.ACTION_PATTERNS)
        if action_matches > 0:
            score += 20
            reasons.append("Action requested")

        # Check for work-related content
        work_matches = self._count_pattern_matches(combined_text, self.WORK_PATTERNS)
        if work_matches > 0:
            score += 15
            reasons.append("Work-related content")

        # Check for newsletters (lower priority)
        newsletter_matches = self._count_pattern_matches(combined_text, self.NEWSLETTER_PATTERNS)
        if newsletter_matches > 0:
            score -= 25
            reasons.append("Newsletter or digest")

        # Check for promotions (lower priority)
        promo_matches = self._count_pattern_matches(combined_text, self.PROMOTIONAL_PATTERNS)
        if promo_matches > 0:
            score -= 30
            reasons.append("Promotional content")

        # Sender reputation (simplified for v1)
        if self._is_known_trusted_sender(sender):
            score += 10
            reasons.append("From known trusted sender")

        # Clamp score to 0-100
        final_score = max(0, min(100, score))

        # Determine priority level
        if final_score >= self.HIGH_THRESHOLD:
            priority = "high"
        elif final_score >= self.MEDIUM_THRESHOLD:
            priority = "medium"
        else:
            priority = "low"

        return {
            **email,
            "priority_score": final_score,
            "priority": priority,
            "priority_reasons": reasons,
        }

    def rank_emails(self, emails: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Score and rank multiple emails.

        Sorts by:
        1. priority_score (descending)
        2. timestamp (descending - newer first)

        Args:
            emails: List of normalized email dictionaries

        Returns:
            List of scored emails, sorted by priority
        """
        scored_emails = [self.score_email(email) for email in emails]

        # Sort by priority_score (descending), then by timestamp (descending)
        sorted_emails = sorted(
            scored_emails,
            key=lambda e: (
                -e["priority_score"],  # Higher score first
                e.get("timestamp", ""),  # Newer timestamp first (ISO format sorts correctly)
            ),
            reverse=False,  # Reverse only for first key, handled by negative
        )

        # Re-sort correctly: by score descending, then timestamp descending
        sorted_emails = sorted(
            scored_emails,
            key=lambda e: (
                e["priority_score"],  # Higher score first
                e.get("timestamp", ""),  # Lexicographic sort (ISO8601 compatible)
            ),
            reverse=True,  # Descending
        )

        return sorted_emails

    def _count_pattern_matches(self, text: str, patterns: list[str]) -> int:
        """
        Count how many patterns match in the text.

        Args:
            text: Text to search
            patterns: List of regex patterns

        Returns:
            Number of pattern matches
        """
        count = 0
        for pattern in patterns:
            try:
                if re.search(pattern, text, re.IGNORECASE):
                    count += 1
            except re.error:
                # Skip malformed patterns
                pass
        return count

    def _is_known_trusted_sender(self, sender: str) -> bool:
        """
        Determine if sender is from a known trusted organization.

        For v1: Only a basic allowlist.
        In future: Could check against contact book, known companies, etc.

        Args:
            sender: Email sender address

        Returns:
            True if sender is known and trusted
        """
        trusted_domains = [
            "@company.com",
            "@work.com",
            "@manager.com",
        ]

        return any(sender.endswith(domain) for domain in trusted_domains)
