"""
Step 2 Sender Baseline for email priority classification.

Assigns baseline_priority based on sender characteristics if email is not noise.
Only executes if Step 1 (noise filter) did not match.

Baseline assignment rules:
- VIP domains (citchennai.net, classroom.google.com) -> HIGH
- Configured VIP senders (professors, HOD, admin, registrar, recruiters, placement-cell) -> HIGH
- Coding platforms with contest-start within 24h -> HIGH
- Coding platforms general notification -> MEDIUM
- Unknown/default sender -> MEDIUM

CRITICAL: Does NOT implement content overrides (Step 3) or escalation (Step 4).
baseline_priority is frozen at assignment and passed forward for Step 4 eligibility.
"""

from datetime import datetime
from typing import Optional

from jarvis.config.settings import Settings
from jarvis.schemas.email import Email


class SenderBaselineResult:
    """Result of sender baseline classification."""

    def __init__(self, priority: str, source: str):
        self.priority = priority  # "HIGH", "MEDIUM", or "LOW"
        self.source = source  # Source description for diagnostics


class SenderBaseline:
    """
    Step 2: Sender Baseline.

    Assigns baseline priority based on sender domain and sender email.
    Only called if Step 1 (noise filter) did NOT match.

    Conservative approach: Unknown senders default to MEDIUM, not LOW,
    because Step 1 already filters hard noise. LOW is only for Step 1 noise.
    """

    def classify(self, email: Email, config: Settings) -> SenderBaselineResult:
        """
        Classify email based on sender characteristics.

        Args:
            email: Normalized email with sender_email and sender_domain populated
            config: Settings with VIP configuration

        Returns:
            SenderBaselineResult with priority and source
        """

        sender_email = (email.sender_email or "").lower().strip()
        sender_domain = (email.sender_domain or "").lower().strip()

        # Rule 1: VIP domain
        if sender_domain and self._is_vip_domain(sender_domain, config):
            return SenderBaselineResult(priority="HIGH", source=f"vip_domain:{sender_domain}")

        # Rule 2: Known professor
        if sender_email and self._is_known_professor(sender_email, config):
            return SenderBaselineResult(priority="HIGH", source=f"professor:{sender_email}")

        # Rule 3: HOD
        if sender_email and self._is_hod(sender_email, config):
            return SenderBaselineResult(priority="HIGH", source=f"hod:{sender_email}")

        # Rule 4: Admin
        if sender_email and self._is_admin(sender_email, config):
            return SenderBaselineResult(priority="HIGH", source=f"admin:{sender_email}")

        # Rule 5: Registrar
        if sender_email and self._is_registrar(sender_email, config):
            return SenderBaselineResult(priority="HIGH", source=f"registrar:{sender_email}")

        # Rule 6: Recruiter
        if sender_email and self._is_recruiter(sender_email, config):
            return SenderBaselineResult(priority="HIGH", source=f"recruiter:{sender_email}")

        # Rule 7: Placement cell contact
        if sender_email and self._is_placement_cell(sender_email, config):
            return SenderBaselineResult(priority="HIGH", source=f"placement_cell:{sender_email}")

        # Rule 8: Coding platform (check subject for contest-start alert within 24h)
        if sender_domain and self._is_coding_platform(sender_domain, config):
            if self._is_contest_start_alert(email, config):
                return SenderBaselineResult(
                    priority="HIGH",
                    source=f"coding_platform_contest:{sender_domain}"
                )
            else:
                return SenderBaselineResult(
                    priority="MEDIUM",
                    source=f"coding_platform_general:{sender_domain}"
                )

        # Default: Unknown sender
        return SenderBaselineResult(priority="MEDIUM", source="unknown_sender")

    def _is_vip_domain(self, domain: str, config: Settings) -> bool:
        """Check if domain is in VIP domains list."""
        return domain in [d.lower() for d in config.vip_domains]

    def _is_known_professor(self, email: str, config: Settings) -> bool:
        """Check if sender is a configured known professor."""
        return email in [e.lower() for e in config.known_professors]

    def _is_hod(self, email: str, config: Settings) -> bool:
        """Check if sender is a configured HOD."""
        return email in [e.lower() for e in config.hod_emails]

    def _is_admin(self, email: str, config: Settings) -> bool:
        """Check if sender is a configured admin."""
        return email in [e.lower() for e in config.admin_emails]

    def _is_registrar(self, email: str, config: Settings) -> bool:
        """Check if sender is a configured registrar."""
        return email in [e.lower() for e in config.registrar_emails]

    def _is_recruiter(self, email: str, config: Settings) -> bool:
        """Check if sender is a configured recruiter."""
        return email in [e.lower() for e in config.recruiter_emails]

    def _is_placement_cell(self, email: str, config: Settings) -> bool:
        """Check if sender is a configured placement cell contact."""
        return email in [e.lower() for e in config.placement_cell_emails]

    def _is_coding_platform(self, domain: str, config: Settings) -> bool:
        """Check if domain is a recognized coding platform."""
        return domain in [d.lower() for d in config.coding_platforms.keys()]

    def _is_contest_start_alert(self, email: Email, config: Settings) -> bool:
        """
        Detect if email is a contest-start alert from a coding platform
        with the contest starting within 24 hours.

        Conservative heuristic:
        - Subject contains "contest", "round", "competition", "challenge"
        - Subject contains "starts", "begins", "live", "live now"
        - Subject contains "in" or "at" followed by time reference

        This is a conservative heuristic to avoid false positives.
        Real contest notifications typically use clear language like:
        - "Codeforces Round 123 starts in 2 hours"
        - "CodeChef contest goes live now"
        - "LeetCode Weekly Challenge begins at 10 AM"

        Does NOT parse exact time calculations; only looks for keywords
        suggesting immediate start.
        """
        subject_lower = (email.subject or "").lower()
        body_lower = (email.body_text or "").lower()
        combined = f"{subject_lower} {body_lower}"

        # Check for contest-related keywords
        contest_keywords = ["contest", "round", "competition", "challenge"]
        has_contest_keyword = any(kw in subject_lower for kw in contest_keywords)

        if not has_contest_keyword:
            return False

        # Check for start-time keywords
        start_keywords = ["starts", "begins", "live", "live now", "starts in", "begins in", "going live"]
        has_start_keyword = any(kw in combined for kw in start_keywords)

        if not has_start_keyword:
            return False

        # Check for "soon" or "now" or time references like "2 hours", "30 minutes"
        # to indicate imminent start (within 24h)
        time_indicators = [
            "now", "soon", "hours", "minutes", "today", "tonight",
            "in 1 ", "in 2 ", "in 3 ", "in 6 ", "in 12 ",  # hours
            "in 30 ", "in 60 ",  # minutes
        ]
        has_time_indicator = any(ti in combined for ti in time_indicators)

        # If we found contest + start keywords, and at least one time indicator,
        # it's likely a contest-start alert within 24h
        return has_time_indicator
