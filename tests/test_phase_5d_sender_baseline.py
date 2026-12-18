"""
Phase 5D: Step 2 Sender Baseline verification tests.

Tests the deterministic sender baseline classification behavior:
- VIP domains result in HIGH baseline
- Configured VIP senders result in HIGH baseline
- Coding platforms with contest-start alert (within 24h) -> HIGH
- Coding platforms general notification -> MEDIUM
- Unknown/default sender -> MEDIUM
- Exact domain matching (no accidental matches)
- Deterministic results (same input, same output)
"""

from datetime import datetime

import pytest

from friday.config.settings import Settings
from friday.schemas.deadline import DeadlineInfo
from friday.schemas.email import Email
from friday.services.sender_baseline import SenderBaseline

# Resolve forward reference in Email model
Email.model_rebuild()


class TestVIPDomains:
    """VIP domains automatically assign HIGH baseline."""

    def test_citchennai_net_domain_is_high(self):
        """citchennai.net domain -> HIGH"""
        now = datetime.now()
        email = Email(
            email_id="test_d101",
            timestamp=now,
            sender_email="professor@citchennai.net",
            sender_domain="citchennai.net",
            subject="Course Materials",
            body_text="Here are the materials for this week.",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "vip_domain" in result.source
        assert "citchennai.net" in result.source

    def test_classroom_google_com_domain_is_high(self):
        """classroom.google.com domain -> HIGH"""
        now = datetime.now()
        email = Email(
            email_id="test_d102",
            timestamp=now,
            sender_email="noreply@classroom.google.com",
            sender_domain="classroom.google.com",
            subject="Assignment Posted",
            body_text="A new assignment has been posted.",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "vip_domain" in result.source

    def test_case_insensitive_domain_matching(self):
        """Domain matching is case-insensitive."""
        now = datetime.now()
        email = Email(
            email_id="test_d103",
            timestamp=now,
            sender_email="user@CITCHENNAI.NET",
            sender_domain="CitChennai.Net",
            subject="Test",
            body_text="Test",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"

    def test_lookalike_domain_not_matched(self):
        """Similar but different domain is not matched."""
        now = datetime.now()
        email = Email(
            email_id="test_d104",
            timestamp=now,
            sender_email="attacker@citchennai.fake.com",
            sender_domain="citchennai.fake.com",
            subject="Fake Assignment",
            body_text="This looks like an assignment but isn't.",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"


class TestConfiguredVIPSenders:
    """Configured VIP senders automatically assign HIGH baseline."""

    def test_known_professor_is_high(self):
        """Known professor in config -> HIGH"""
        now = datetime.now()
        config = Settings(
            known_professors=["dr.smith@university.edu", "prof.jones@college.org"]
        )

        email = Email(
            email_id="test_d201",
            timestamp=now,
            sender_email="dr.smith@university.edu",
            sender_domain="university.edu",
            subject="Graded",
            body_text="Your exam has been graded.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "professor" in result.source

    def test_hod_is_high(self):
        """HOD in config -> HIGH"""
        now = datetime.now()
        config = Settings(
            hod_emails=["hod@department.edu"]
        )

        email = Email(
            email_id="test_d202",
            timestamp=now,
            sender_email="hod@department.edu",
            sender_domain="department.edu",
            subject="Important Notice",
            body_text="Department announcement.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "hod" in result.source

    def test_admin_is_high(self):
        """Admin in config -> HIGH"""
        now = datetime.now()
        config = Settings(
            admin_emails=["admin@college.edu"]
        )

        email = Email(
            email_id="test_d203",
            timestamp=now,
            sender_email="admin@college.edu",
            sender_domain="college.edu",
            subject="System Update",
            body_text="System maintenance notice.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "admin" in result.source

    def test_registrar_is_high(self):
        """Registrar in config -> HIGH"""
        now = datetime.now()
        config = Settings(
            registrar_emails=["registrar@college.edu"]
        )

        email = Email(
            email_id="test_d204",
            timestamp=now,
            sender_email="registrar@college.edu",
            sender_domain="college.edu",
            subject="Grade Report",
            body_text="Your grades are ready.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "registrar" in result.source

    def test_recruiter_is_high(self):
        """Recruiter in config -> HIGH"""
        now = datetime.now()
        config = Settings(
            recruiter_emails=["recruiter@company.com"]
        )

        email = Email(
            email_id="test_d205",
            timestamp=now,
            sender_email="recruiter@company.com",
            sender_domain="company.com",
            subject="Job Opportunity",
            body_text="We have an opening for you.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "recruiter" in result.source

    def test_placement_cell_is_high(self):
        """Placement cell contact in config -> HIGH"""
        now = datetime.now()
        config = Settings(
            placement_cell_emails=["placement@college.edu"]
        )

        email = Email(
            email_id="test_d206",
            timestamp=now,
            sender_email="placement@college.edu",
            sender_domain="college.edu",
            subject="Internship Alert",
            body_text="New internship opportunity.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "placement_cell" in result.source

    def test_case_insensitive_vip_sender_matching(self):
        """VIP sender matching is case-insensitive."""
        now = datetime.now()
        config = Settings(
            known_professors=["Dr.Smith@University.Edu"]
        )

        email = Email(
            email_id="test_d207",
            timestamp=now,
            sender_email="dr.smith@university.edu",
            sender_domain="university.edu",
            subject="Test",
            body_text="Test",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"


class TestCodingPlatforms:
    """Coding platforms get HIGH for contest alerts, MEDIUM for general."""

    def test_coding_platform_contest_start_alert_within_24h_is_high(self):
        """Coding platform contest-start alert within 24h -> HIGH"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codechef.com": "CodeChef"}
        )

        email = Email(
            email_id="test_d301",
            timestamp=now,
            sender_email="noreply@codechef.com",
            sender_domain="codechef.com",
            subject="CodeChef Round 123 starts in 2 hours!",
            body_text="Get ready! The contest begins in 2 hours.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"
        assert "coding_platform_contest" in result.source

    def test_coding_platform_general_notification_is_medium(self):
        """Coding platform general notification -> MEDIUM"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codechef.com": "CodeChef"}
        )

        email = Email(
            email_id="test_d302",
            timestamp=now,
            sender_email="noreply@codechef.com",
            sender_domain="codechef.com",
            subject="Weekly Problems Digest",
            body_text="Check out this week's interesting problems.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert "coding_platform_general" in result.source

    def test_codeforces_contest_start_alert_is_high(self):
        """Codeforces contest-start alert -> HIGH"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codeforces.com": "Codeforces"}
        )

        email = Email(
            email_id="test_d303",
            timestamp=now,
            sender_email="codeforces@codeforces.com",
            sender_domain="codeforces.com",
            subject="Codeforces Round 456 begins in 1 hour!",
            body_text="Be ready to compete!",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"

    def test_leetcode_contest_notification_no_time_is_medium(self):
        """Coding platform contest without time reference -> MEDIUM"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"leetcode.com": "LeetCode"}
        )

        email = Email(
            email_id="test_d304",
            timestamp=now,
            sender_email="noreply@leetcode.com",
            sender_domain="leetcode.com",
            subject="Weekly Challenge",
            body_text="A new weekly challenge is available.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"

    def test_contest_alert_30_minutes_is_high(self):
        """Contest starting in 30 minutes -> HIGH"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"hackerrank.com": "HackerRank"}
        )

        email = Email(
            email_id="test_d305",
            timestamp=now,
            sender_email="noreply@hackerrank.com",
            sender_domain="hackerrank.com",
            subject="Coding Challenge starts in 30 minutes!",
            body_text="Prepare your environment.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"

    def test_contest_alert_today_is_high(self):
        """Contest today -> HIGH"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codechef.com": "CodeChef"}
        )

        email = Email(
            email_id="test_d306",
            timestamp=now,
            sender_email="noreply@codechef.com",
            sender_domain="codechef.com",
            subject="CodeChef Contest Tonight",
            body_text="Contest starts tonight!",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"

    def test_contest_alert_now_is_high(self):
        """Contest starting now -> HIGH"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codeforces.com": "Codeforces"}
        )

        email = Email(
            email_id="test_d307",
            timestamp=now,
            sender_email="codeforces@codeforces.com",
            sender_domain="codeforces.com",
            subject="Contest is live now!",
            body_text="The contest is happening now.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"


class TestUnknownSenders:
    """Unknown/default senders get MEDIUM (not LOW, Step 1 filters noise)."""

    def test_unknown_domain_is_medium(self):
        """Unknown domain -> MEDIUM"""
        now = datetime.now()
        email = Email(
            email_id="test_d401",
            timestamp=now,
            sender_email="random@unknown-domain.com",
            sender_domain="unknown-domain.com",
            subject="Hello",
            body_text="Just checking in.",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"

    def test_empty_sender_domain_is_medium(self):
        """Empty sender domain -> MEDIUM"""
        now = datetime.now()
        email = Email(
            email_id="test_d402",
            timestamp=now,
            sender_email="user@localhost",
            sender_domain="",
            subject="Local message",
            body_text="This is local.",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"

    def test_none_sender_email_is_medium(self):
        """None sender email -> MEDIUM"""
        now = datetime.now()
        email = Email(
            email_id="test_d403",
            timestamp=now,
            sender_email="",
            sender_domain="random.com",
            subject="Anonymous",
            body_text="No sender info.",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"

    def test_urgent_looking_unknown_sender_still_medium(self):
        """Unknown sender with urgent language -> MEDIUM (not promoted)"""
        now = datetime.now()
        email = Email(
            email_id="test_d404",
            timestamp=now,
            sender_email="urgent@unknown.com",
            sender_domain="unknown.com",
            subject="URGENT: Action Required!",
            body_text="This is extremely urgent. You must act now!",
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"


class TestBoundariesAndPrecedence:
    """Step 1 noise must never reach Step 2; Step 2 assigns baseline."""

    def test_step1_noise_email_must_not_reach_step2(self):
        """
        Step 1 noise emails never reach Step 2.
        This test confirms Step 2's role: it only runs for non-noise emails.
        """
        now = datetime.now()

        # Simulate: Step 1 already classified this as noise
        email_from_step1_noise = Email(
            email_id="noise_d501",
            timestamp=now,
            sender_email="bulk@newsletter.com",
            sender_domain="newsletter.com",
            subject="Newsletter",
            body_text="Check our products.",
            has_unsubscribe_link=True,  # Step 1 would catch this
        )

        config = Settings()
        baseline = SenderBaseline()
        result = baseline.classify(email_from_step1_noise, config)

        # Step 2 doesn't know about Step 1 noise classification
        # It just sees an email from newsletter.com and returns MEDIUM (default)
        # In the real workflow, Step 1 would STOP before reaching Step 2
        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"

    def test_vip_domain_precedence_over_other_signals(self):
        """VIP domain takes precedence (checked first)."""
        now = datetime.now()
        config = Settings(
            vip_domains=["citchennai.net"],
            known_professors=[],  # Not configured
        )

        email = Email(
            email_id="test_d502",
            timestamp=now,
            sender_email="someone@citchennai.net",
            sender_domain="citchennai.net",
            subject="Test",
            body_text="Test",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        # Should match VIP domain first, not check if sender is known professor
        assert result.priority == "HIGH"
        assert "vip_domain" in result.source

    def test_vip_sender_priority_over_coding_platform(self):
        """VIP sender precedence: professor from coding platform domain."""
        now = datetime.now()
        config = Settings(
            known_professors=["prof@codechef.com"],
            coding_platforms={"codechef.com": "CodeChef"},
        )

        email = Email(
            email_id="test_d503",
            timestamp=now,
            sender_email="prof@codechef.com",
            sender_domain="codechef.com",
            subject="Coding Challenge",
            body_text="General notification",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        # Professor should be checked before coding platform general logic
        assert result.priority == "HIGH"
        assert "professor" in result.source

    def test_deterministic_same_input_same_output(self):
        """Same email and config always return same result."""
        now = datetime.now()
        config = Settings()

        email = Email(
            email_id="test_d504",
            timestamp=now,
            sender_email="user@example.com",
            sender_domain="example.com",
            subject="Test",
            body_text="Test email",
        )

        baseline = SenderBaseline()

        result1 = baseline.classify(email, config)
        result2 = baseline.classify(email, config)
        result3 = baseline.classify(email, config)

        assert result1.priority == result2.priority == result3.priority
        assert result1.source == result2.source == result3.source


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_empty_config_lists(self):
        """Empty VIP config lists -> unknown sender -> MEDIUM"""
        now = datetime.now()
        config = Settings(
            vip_domains=[],
            known_professors=[],
            hod_emails=[],
            admin_emails=[],
            registrar_emails=[],
            recruiter_emails=[],
            placement_cell_emails=[],
            coding_platforms={},
        )

        email = Email(
            email_id="test_d601",
            timestamp=now,
            sender_email="someone@somewhere.com",
            sender_domain="somewhere.com",
            subject="Test",
            body_text="Test",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert result.source == "unknown_sender"

    def test_whitespace_in_sender_email(self):
        """Leading/trailing whitespace in sender email is handled."""
        now = datetime.now()
        config = Settings(
            known_professors=["prof@college.edu"]
        )

        email = Email(
            email_id="test_d602",
            timestamp=now,
            sender_email="  prof@college.edu  ",
            sender_domain="college.edu",
            subject="Test",
            body_text="Test",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        # Whitespace should be stripped
        assert result.priority == "HIGH"

    def test_contest_with_multiple_time_indicators(self):
        """Contest alert with multiple time indicators -> HIGH"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codechef.com": "CodeChef"}
        )

        email = Email(
            email_id="test_d603",
            timestamp=now,
            sender_email="noreply@codechef.com",
            sender_domain="codechef.com",
            subject="CodeChef Contest in 3 hours!",
            body_text="The contest starts in 3 hours and will run for 5 hours.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "HIGH"

    def test_contest_without_contest_keyword(self):
        """Time indicator without contest keyword -> MEDIUM"""
        now = datetime.now()
        config = Settings(
            coding_platforms={"codechef.com": "CodeChef"}
        )

        email = Email(
            email_id="test_d604",
            timestamp=now,
            sender_email="noreply@codechef.com",
            sender_domain="codechef.com",
            subject="Notification in 2 hours",
            body_text="Something happens in 2 hours.",
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
        assert "coding_platform_general" in result.source

    def test_very_long_email_body(self):
        """Very long email body doesn't cause issues."""
        now = datetime.now()
        config = Settings()

        email = Email(
            email_id="test_d605",
            timestamp=now,
            sender_email="user@unknown.com",
            sender_domain="unknown.com",
            subject="Test",
            body_text="x" * 50000,  # Very long body
        )

        baseline = SenderBaseline()
        result = baseline.classify(email, config)

        assert result.priority == "MEDIUM"
