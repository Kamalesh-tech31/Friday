"""
Phase 5C: Step 1 Hard Noise Filter verification tests.

Tests the deterministic noise classification behavior:
- Hard signals (unsubscribe, bulk platform) always result in LOW + COUNT_ONLY
- Cold/mass marketing detection is conservative
- Non-noise emails do not get a baseline_priority assigned
"""

from datetime import datetime

import pytest

from jarvis.schemas.deadline import DeadlineInfo
from jarvis.schemas.email import Email
from jarvis.services.noise_filter import NoiseFilter

# Resolve forward reference in Email model
Email.model_rebuild()


class TestHardSignalUnsubscribe:
    """Unsubscribe link is a hard signal for noise."""

    def test_unsubscribe_link_is_low_count_only(self):
        """Email with has_unsubscribe_link=True -> LOW + COUNT_ONLY"""
        now = datetime.now()
        email = Email(
            email_id="test_123",
            timestamp=now,
            subject="Newsletter",
            body_text="Check out our latest products.",
            has_unsubscribe_link=True,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"

    def test_unsubscribe_link_overrides_urgent_language(self):
        """Unsubscribe link -> LOW even with urgent language"""
        now = datetime.now()
        email = Email(
            email_id="test_124",
            timestamp=now,
            subject="URGENT: Limited Time Offer!",
            body_text="ACT NOW! This offer expires tomorrow! Unsubscribe link below.",
            has_unsubscribe_link=True,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"


class TestHardSignalBulkPlatform:
    """Bulk platform tag is a hard signal for noise."""

    def test_bulk_platform_is_low_count_only(self):
        """Email with is_bulk_platform=True -> LOW + COUNT_ONLY"""
        now = datetime.now()
        email = Email(
            email_id="test_201",
            timestamp=now,
            subject="Weekly Newsletter from MailChimp",
            body_text="Here are your weekly updates.",
            has_unsubscribe_link=False,
            is_bulk_platform=True,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"

    def test_bulk_platform_with_deadline_still_low(self):
        """Bulk platform -> LOW even with deadline mention"""
        now = datetime.now()
        email = Email(
            email_id="test_202",
            timestamp=now,
            subject="Submit by Friday!",
            body_text="Deadline: Friday 5 PM. Click here to join our mailing list.",
            has_unsubscribe_link=False,
            is_bulk_platform=True,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"

    def test_bulk_platform_with_action_required_still_low(self):
        """Bulk platform -> LOW even with 'action required'"""
        now = datetime.now()
        email = Email(
            email_id="test_203",
            timestamp=now,
            subject="Action Required: Confirm Your Email",
            body_text="Please confirm your email. This is from our bulk marketing platform.",
            has_unsubscribe_link=False,
            is_bulk_platform=True,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"


class TestHardSignalBoth:
    """Both hard signals present."""

    def test_both_unsubscribe_and_bulk_is_low(self):
        """Email with both unsubscribe and bulk_platform -> LOW"""
        now = datetime.now()
        email = Email(
            email_id="test_300",
            timestamp=now,
            subject="Newsletter",
            body_text="Subscribe to our list.",
            has_unsubscribe_link=True,
            is_bulk_platform=True,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"


class TestHardSignalNotMatched:
    """Neither hard signal present."""

    def test_no_hard_signals_not_matched(self):
        """Email with no hard signals -> NOT MATCHED"""
        now = datetime.now()
        email = Email(
            email_id="test_400",
            timestamp=now,
            subject="Project Update",
            body_text="Your project status is ready for review.",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False
        assert result.priority is None
        assert result.display_mode is None


class TestConservativeMarketing:
    """Conservative heuristic for cold/mass marketing."""

    def test_generic_greeting_alone_not_noise(self):
        """Generic greeting alone is insufficient -> NOT MATCHED"""
        now = datetime.now()
        email = Email(
            email_id="test_501",
            timestamp=now,
            subject="Hello",
            body_text="Dear User, here is important information about your account.",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_unknown_sender_alone_not_noise(self):
        """Unknown sender alone is insufficient -> NOT MATCHED"""
        now = datetime.now()
        email = Email(
            email_id="test_502",
            timestamp=now,
            sender_email="marketing@example.com",
            subject="Opportunity for you",
            body_text="We have a great opportunity that might interest you.",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_urgency_keyword_alone_not_noise(self):
        """'Urgent' alone is insufficient -> NOT MATCHED"""
        now = datetime.now()
        email = Email(
            email_id="test_503",
            timestamp=now,
            subject="URGENT: Review Required",
            body_text="This is urgent. Please review the attached document.",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_marketing_wording_alone_not_noise(self):
        """Marketing language alone is insufficient -> NOT MATCHED"""
        now = datetime.now()
        email = Email(
            email_id="test_504",
            timestamp=now,
            subject="Special Offer Inside",
            body_text="We have a special offer just for you. Don't miss this exclusive deal!",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_normal_informational_email_not_noise(self):
        """Normal informational email without hard signals -> NOT MATCHED"""
        now = datetime.now()
        email = Email(
            email_id="test_505",
            timestamp=now,
            subject="Class Schedule Updated",
            body_text="The class schedule for next semester has been posted. You can view it in your portal.",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False


class TestColdMassMarketing:
    """Cold/mass marketing detection with multiple signals."""

    def test_generic_greeting_and_closing_and_marketing_is_noise(self):
        """Multiple generic + marketing signals with no personalization -> noise"""
        now = datetime.now()
        email = Email(
            email_id="test_601",
            timestamp=now,
            subject="Exclusive Opportunity",
            body_text=(
                "Dear Valued Customer,\n"
                "We have an exclusive offer just for you!\n"
                "Limited time only. Don't miss this special deal.\n"
                "Best regards,\n"
                "The Marketing Team"
            ),
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"

    def test_cold_mass_marketing_with_direct_ask_not_noise(self):
        """Cold marketing language + direct personalized ask -> NOT noise"""
        now = datetime.now()
        email = Email(
            email_id="test_602",
            timestamp=now,
            subject="Action Required for Your Project",
            body_text=(
                "Dear Student,\n"
                "Your final project submission is due by Friday.\n"
                "Please submit your project proposal using the course portal.\n"
                "We look forward to your submission.\n"
                "Best regards,\n"
                "Prof. Smith"
            ),
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_generic_with_personalization_not_noise(self):
        """Generic language but with personalized context -> NOT noise"""
        now = datetime.now()
        email = Email(
            email_id="test_603",
            timestamp=now,
            subject="Regards",
            body_text=(
                "Dear User,\n"
                "Your CS101 assignment is ready for grading.\n"
                "Please review the feedback on your submission.\n"
                "Sincerely,\n"
                "Prof. Johnson"
            ),
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_pure_marketing_no_direct_ask_is_noise(self):
        """Pure marketing with no direct ask -> noise"""
        now = datetime.now()
        email = Email(
            email_id="test_604",
            timestamp=now,
            subject="Special Offer",
            body_text=(
                "Dear Friend,\n"
                "We have an amazing limited-time offer for you!\n"
                "This exclusive promotion is available today only.\n"
                "Get your special discount now!\n"
                "Thank you,\n"
                "The Sales Team"
            ),
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        assert result.priority == "LOW"


class TestNoiseResultBoundary:
    """Verify noise results have correct structure."""

    def test_noise_has_baseline_priority_none(self):
        """Noise email does not have baseline_priority assigned"""
        now = datetime.now()
        email = Email(
            email_id="test_701",
            timestamp=now,
            subject="Newsletter",
            body_text="Subscribe to our mailing list.",
            has_unsubscribe_link=True,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is True
        # The result object should NOT contain a baseline_priority field
        # (baseline is assigned later, not by filter)
        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"

    def test_non_noise_does_not_invent_baseline(self):
        """Non-noise email does not get baseline_priority from filter"""
        now = datetime.now()
        email = Email(
            email_id="test_702",
            timestamp=now,
            subject="Project Status",
            body_text="Your project is complete.",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False
        assert result.priority is None
        assert result.display_mode is None


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_none_values_treated_as_false(self):
        """has_unsubscribe_link=None is treated as not matched"""
        now = datetime.now()
        email = Email(
            email_id="test_801",
            timestamp=now,
            subject="Hello",
            body_text="This is a message.",
            has_unsubscribe_link=None,  # Not detected
            is_bulk_platform=None,  # Not detected
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_empty_email_body_no_crash(self):
        """Empty email body does not crash filter"""
        now = datetime.now()
        email = Email(
            email_id="test_802",
            timestamp=now,
            subject="",
            body_text="",
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        assert result.matched is False

    def test_very_long_email_no_crash(self):
        """Very long email body does not crash filter"""
        now = datetime.now()
        long_body = "A" * 10000
        email = Email(
            email_id="test_803",
            timestamp=now,
            subject="Test",
            body_text=long_body,
            has_unsubscribe_link=False,
            is_bulk_platform=False,
        )

        filter_obj = NoiseFilter()
        result = filter_obj.classify(email)

        # Should not crash
        assert result is not None
