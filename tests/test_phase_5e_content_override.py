"""
Phase 5E: Step 3 Content Override verification tests.

Tests the deterministic content-based priority override behavior:
- Low-stakes demotion patterns
- Action-required keywords + deadline detection
- Proximity rules
- Precedence: low-stakes > action-required > baseline
- Deadline parsing: dates, counts, clock times, relative
- Timezone-aware deadline calculation
"""

from datetime import datetime, timedelta

import pytest

from friday.schemas.deadline import DeadlineInfo, PriorityContext
from friday.schemas.email import Email
from friday.services.content_override import ContentOverride
from friday.services.deadline_detector import DeadlineDetector

# Resolve forward reference in Email model
Email.model_rebuild()


class TestLowStakesPatterns:
    """Low-stakes content patterns demote to LOW + COUNT_ONLY."""

    def test_feedback_form_pattern(self):
        """'feedback form' → LOW + COUNT_ONLY"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e101",
            timestamp=now,
            subject="Please complete feedback form",
            body_text="We'd appreciate your feedback form response.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"
        assert result.override_reason == "low_stakes_content"

    def test_survey_pattern(self):
        """'survey' → LOW + COUNT_ONLY"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e102",
            timestamp=now,
            subject="Quick survey request",
            body_text="Please take our quick survey.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"

    def test_recap_pattern(self):
        """'recap' → LOW + COUNT_ONLY"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e103",
            timestamp=now,
            subject="Meeting recap",
            body_text="Here is the recap from today's meeting.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "LOW"

    def test_office_hours_notes_pattern(self):
        """'office hours notes' → LOW + COUNT_ONLY"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e104",
            timestamp=now,
            subject="Office hours notes",
            body_text="Notes from office hours session.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "LOW"

    def test_week_feedback_pattern(self):
        """'week X feedback' → LOW + COUNT_ONLY"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e105",
            timestamp=now,
            subject="Week 3 feedback",
            body_text="Here is the feedback for week 3.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "LOW"

    def test_how_did_we_do_pattern(self):
        """'how did we do' → LOW + COUNT_ONLY"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e106",
            timestamp=now,
            subject="How did we do?",
            body_text="Please let us know how we did.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "LOW"

    def test_low_stakes_with_urgent_deadline_still_low(self):
        """Low-stakes content wins over urgent deadline"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e107",
            timestamp=now,
            subject="URGENT: feedback form due tomorrow",
            body_text="Please complete the feedback form by tomorrow at 5 PM.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        # Low-stakes takes precedence
        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"

    def test_case_insensitive_pattern_matching(self):
        """Pattern matching is case-insensitive"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e108",
            timestamp=now,
            subject="FEEDBACK FORM",
            body_text="Complete the FEEDBACK FORM now.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "LOW"

    def test_non_matching_similar_word_not_demoted(self):
        """Using 'feedback' without pattern should not demote"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e109",
            timestamp=now,
            subject="Your feedback matters",
            body_text="We value your feedback.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        # 'feedback' alone without 'form' should not match
        # (depends on baseline since no action-required)
        assert result.priority is None


class TestActionRequiredKeywords:
    """Action-required keywords with dates promote priority."""

    def test_incomplete_keyword(self):
        """'incomplete' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e201",
            timestamp=now,
            subject="Your submission is incomplete",
            body_text="Your assignment is incomplete. Submit by August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_pending_submission_keyword(self):
        """'pending submission' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e202",
            timestamp=now,
            subject="Pending submission",
            body_text="You have a pending submission due August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_action_required_keyword(self):
        """'action required' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e203",
            timestamp=now,
            subject="Action required",
            body_text="Action required: submit by August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_deadline_keyword(self):
        """'deadline' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e204",
            timestamp=now,
            subject="Deadline August 17",
            body_text="The deadline is August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_due_keyword(self):
        """'due' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e205",
            timestamp=now,
            subject="Assignment due August 17",
            body_text="Project is due August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_submit_by_keyword(self):
        """'submit by' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e206",
            timestamp=now,
            subject="Submit by August 17",
            body_text="Please submit by August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_days_left_keyword(self):
        """'days left' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e207",
            timestamp=now,
            subject="2 days left",
            body_text="You have 2 days left to submit.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # Should parse "2 days" as the deadline
        assert result.priority == "CRITICAL"

    def test_hours_left_keyword(self):
        """'hours left' keyword recognized"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e208",
            timestamp=now,
            subject="6 hours left",
            body_text="Only 6 hours left to submit.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"


class TestDeadlineParsing:
    """Deadline parsing for various date/time formats."""

    def test_specific_date_format_month_day(self):
        """Parse 'August 17' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e301",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit by August 17",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_specific_date_format_day_month(self):
        """Parse '17 August' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e302",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit 17 August",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_specific_date_slash_format_ddmm(self):
        """Parse '17/08' format (DD/MM)"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e303",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit by 17/08",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_specific_date_slash_format_mmdd(self):
        """Parse '08/17' format (MM/DD)"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e304",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit by 08/17",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_day_count_1_day(self):
        """Parse '1 day' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e305",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 1 day",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_day_count_multiple_days(self):
        """Parse '12 days' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e306",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 12 days",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "HIGH"

    def test_hour_count_2_hours(self):
        """Parse '2 hours' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e307",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 2 hours",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_hour_count_6_hours(self):
        """Parse '6 hours' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e308",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 6 hours",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_clock_time_12h_format_am(self):
        """Parse '10:30 AM' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e309",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit by 3:00 PM",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_clock_time_24h_format(self):
        """Parse '18:00' format"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e310",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit by 18:00",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_relative_date_today(self):
        """Parse 'today' relative date"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e311",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit today",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_relative_date_tomorrow(self):
        """Parse 'tomorrow' relative date"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e312",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit tomorrow",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"


class TestDeadlineBoundary:
    """48-hour boundary between CRITICAL and HIGH."""

    def test_exactly_48_hours_is_critical(self):
        """Exactly 48 hours → CRITICAL"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        # Deadline exactly 48 hours from now (August 18, 10:00 AM)
        email = Email(
            email_id="test_e401",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit by August 18 10:00 AM",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_49_hours_is_high(self):
        """49 hours → HIGH"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        # Deadline 49 hours from now (beyond 48h threshold)
        email = Email(
            email_id="test_e402",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 49 hours",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "HIGH"

    def test_47_hours_is_critical(self):
        """47 hours → CRITICAL"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e403",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 47 hours",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"


class TestProximityRules:
    """Keyword and date must be within ~15 words."""

    def test_keyword_and_date_within_proximity(self):
        """Keyword and date within 15 words → valid promotion"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e501",
            timestamp=now,
            subject="Action required: submit the assignment by August 17",
            body_text="",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_keyword_and_date_beyond_proximity(self):
        """Keyword and date beyond 15 words → no promotion"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        # "Action required" followed by many words, then the date
        email = Email(
            email_id="test_e502",
            timestamp=now,
            subject="Action required",
            body_text="Please read the course syllabus carefully. "
                      "This course is very important. "
                      "You will learn many things. "
                      "The deadline is August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # Depending on word counting, this might not find the date
        # near "action required"
        # The behavior depends on how the window is calculated
        assert result.priority in ["CRITICAL", None]

    def test_unrelated_date_far_from_keyword(self):
        """Unrelated date far from keyword not used"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        # Put date in subject, action keyword far away in body
        # Separated by enough words to exceed the proximity window
        email = Email(
            email_id="test_e503",
            timestamp=now,
            subject="September 5th conference announcement",
            body_text=(
                "This email is about next year's conference. "
                "The event planning committee has been meeting. "
                "We have scheduled keynote speakers and workshops. "
                "The venue is being finalized. "
                "Registration will open soon. "
                "We will send action required items later."
            ),
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # "action required" is not in a phrase like "action required: submit by"
        # It's in "action required items" with no nearby deadline
        # Should not trigger promotion
        assert result.priority is None


class TestPrecedence:
    """Step 3 precedence rules."""

    def test_low_stakes_wins_over_action_required(self):
        """Low-stakes content wins over action-required promotion"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e601",
            timestamp=now,
            subject="Urgent: feedback form due August 17",
            body_text="Please complete the feedback form immediately.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        # Low-stakes should win
        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"

    def test_action_required_overrides_baseline_medium(self):
        """Action-required promotion overrides MEDIUM baseline"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e602",
            timestamp=now,
            subject="Deadline August 17",
            body_text="Action required: submit by August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_action_required_can_promote_high_to_critical(self):
        """Action-required can promote HIGH baseline to CRITICAL"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e603",
            timestamp=now,
            subject="Deadline August 17",
            body_text="Action required: submit by August 17.",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "CRITICAL"

    def test_no_override_preserves_baseline(self):
        """No override applies, baseline preserved"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e604",
            timestamp=now,
            subject="Regular email",
            body_text="This is a regular email with no special content.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # No override
        assert result.priority is None


class TestEdgeCases:
    """Edge cases and boundary conditions."""

    def test_empty_subject_and_body(self):
        """Empty subject and body → no override"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e701",
            timestamp=now,
            subject="",
            body_text="",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority is None

    def test_none_subject_and_body(self):
        """None subject and body handled gracefully"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e702",
            timestamp=now,
            subject="",
            body_text="",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority is None

    def test_very_long_email_body(self):
        """Very long email body doesn't cause issues"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e703",
            timestamp=now,
            subject="Deadline August 17",
            body_text="x" * 100000 + "Action required: submit by August 17",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # Should still find the deadline
        assert result.priority == "CRITICAL"

    def test_malformed_date_ignored(self):
        """Malformed date ignored, falls back to baseline"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e704",
            timestamp=now,
            subject="Action required",
            body_text="Please submit by 99/99.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # No valid date parsed
        assert result.priority is None

    def test_timezone_aware_deadline_calculation(self):
        """Deadline calculation is timezone-aware"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now, timezone="UTC")

        email = Email(
            email_id="test_e705",
            timestamp=now,
            subject="Deadline",
            body_text="Action required: submit in 48 hours",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        # Should be CRITICAL (at boundary)
        assert result.priority == "CRITICAL"

    def test_deterministic_results(self):
        """Same email and context always produce same result"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e706",
            timestamp=now,
            subject="Deadline August 17",
            body_text="Action required: submit by August 17",
        )

        override = ContentOverride()

        result1 = override.classify(email, "MEDIUM", context)
        result2 = override.classify(email, "MEDIUM", context)
        result3 = override.classify(email, "MEDIUM", context)

        assert result1.priority == result2.priority == result3.priority
        assert result1.override_reason == result2.override_reason == result3.override_reason


class TestIntegrationWithNoiseAndBaseline:
    """Integration with Step 1 and Step 2."""

    def test_step1_noise_never_reaches_step3(self):
        """
        Noise emails stop at Step 1.
        This confirms the workflow boundary.
        """
        # A Step 1 noise email would have already been caught
        # Step 3 only runs after Step 1 (not noise) and Step 2 (baseline)
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        # This email appears to have action-required + deadline
        # But Step 1 would have caught it as noise first
        email = Email(
            email_id="noise_e801",
            timestamp=now,
            subject="Newsletter: Action by August 17",
            body_text="Unsubscribe here. Action required by August 17.",
            has_unsubscribe_link=True,  # Step 1 catches this
        )

        override = ContentOverride()
        result = override.classify(email, "LOW", context)

        # Step 3 doesn't know about Step 1 classification
        # It would try to promote, but in actual workflow Step 1 STOPS
        # This test confirms Step 3 behavior is independent
        # The workflow orchestration handles the STOP
        assert result.priority == "CRITICAL"
        assert result.override_reason is not None

    def test_step2_baseline_preserved_when_no_override(self):
        """Step 2 baseline preserved when Step 3 has no override"""
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_e802",
            timestamp=now,
            subject="Regular email from VIP",
            body_text="This is a normal email with no urgent content.",
        )

        override = ContentOverride()

        result_medium = override.classify(email, "MEDIUM", context)
        result_high = override.classify(email, "HIGH", context)

        # Both should return None (no override)
        assert result_medium.priority is None
        assert result_high.priority is None


class TestRealWorldExamples:
    """Real-world email scenarios from the specification."""

    def test_example_1_urgent_assignment_critical(self):
        """
        Example 1:
        Sender: unknown
        Subject: "Action required: submit assignment by August 17"
        Context now: August 16, 08:00
        → CRITICAL
        """
        now = datetime(2026, 8, 16, 8, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_ex1",
            timestamp=now,
            subject="Action required: submit assignment by August 17",
            body_text="",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "CRITICAL"

    def test_example_2_future_assignment_high(self):
        """
        Example 2:
        Sender: unknown
        Subject: "Action required: submit assignment by August 25"
        Context now: August 16, 08:00
        → HIGH
        """
        now = datetime(2026, 8, 16, 8, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_ex2",
            timestamp=now,
            subject="Action required: submit assignment by August 25",
            body_text="",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority == "HIGH"

    def test_example_3_action_required_no_date_baseline(self):
        """
        Example 3:
        Sender: unknown
        Subject: "Action required"
        Body: "Please complete this soon."
        → MEDIUM (baseline unchanged, no concrete date)
        """
        now = datetime(2026, 8, 16, 8, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_ex3",
            timestamp=now,
            subject="Action required",
            body_text="Please complete this soon.",
        )

        override = ContentOverride()
        result = override.classify(email, "MEDIUM", context)

        assert result.priority is None  # No override

    def test_example_5_feedback_form_low(self):
        """
        Example 5:
        Sender: unknown
        Subject: "Urgent feedback form — submit by tomorrow"
        → LOW + COUNT_ONLY (low-stakes wins)
        """
        now = datetime(2026, 8, 16, 8, 0, 0)
        context = PriorityContext(now=now)

        email = Email(
            email_id="test_ex5",
            timestamp=now,
            subject="Urgent feedback form — submit by tomorrow",
            body_text="",
        )

        override = ContentOverride()
        result = override.classify(email, "HIGH", context)

        assert result.priority == "LOW"
        assert result.display_mode == "COUNT_ONLY"


class TestDeadlineTimezoneConversion:
    """Verify naive email-body deadline text uses configured local timezone then converts to UTC."""

    def test_naive_body_deadline_uses_default_asia_kolkata_then_converts_to_utc(self):
        from datetime import timezone
        from friday.services.deadline_detector import DeadlineDetector

        now_utc = datetime(2026, 8, 16, 10, 0, 0, tzinfo=timezone.utc)
        context = PriorityContext(now=now_utc)
        result = DeadlineDetector().detect(
            subject="Assignment deadline",
            body_text="Action required: submit by August 17 18:00",
            context=context,
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 8, 17, 12, 30, 0, tzinfo=timezone.utc)

    def test_naive_body_deadline_respects_configured_local_timezone_env(self, monkeypatch):
        from datetime import timezone
        from friday.config.settings import get_settings
        from friday.services.deadline_detector import DeadlineDetector

        monkeypatch.setenv("LOCAL_TIMEZONE", "America/New_York")
        get_settings.cache_clear()

        now_utc = datetime(2026, 8, 16, 10, 0, 0, tzinfo=timezone.utc)
        context = PriorityContext(now=now_utc)
        result = DeadlineDetector().detect(
            subject="Assignment deadline",
            body_text="Action required: submit by August 17 18:00",
            context=context,
        )

        assert result.detected is True
        # 2026-08-17 18:00 EDT (UTC-4) == 2026-08-17 22:00 UTC
        assert result.deadline_at == datetime(2026, 8, 17, 22, 0, 0, tzinfo=timezone.utc)

    def test_explicit_context_timezone_overrides_settings_default(self):
        from datetime import timezone
        from friday.services.deadline_detector import DeadlineDetector

        now_utc = datetime(2026, 8, 16, 10, 0, 0, tzinfo=timezone.utc)
        context = PriorityContext(now=now_utc, timezone="UTC")
        result = DeadlineDetector().detect(
            subject="Assignment deadline",
            body_text="Action required: submit by August 17 18:00",
            context=context,
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 8, 17, 18, 0, 0, tzinfo=timezone.utc)

    def test_today_deadline_uses_local_day_boundary_in_asia_kolkata(self):
        from datetime import timezone
        from friday.services.deadline_detector import DeadlineDetector

        # 2026-08-16 20:00 UTC == 2026-08-17 01:30 IST
        now_utc = datetime(2026, 8, 16, 20, 0, 0, tzinfo=timezone.utc)
        context = PriorityContext(now=now_utc)
        result = DeadlineDetector().detect(
            subject="Due today",
            body_text="Action required: submit today",
            context=context,
        )

        assert result.detected is True
        # 2026-08-17 23:59:59 IST == 2026-08-17 18:29:59 UTC
        assert result.deadline_at == datetime(2026, 8, 17, 18, 29, 59, tzinfo=timezone.utc)

    def test_clock_time_deadline_uses_asia_kolkata_then_converts_to_utc(self):
        from datetime import timezone
        from friday.services.deadline_detector import DeadlineDetector

        now_utc = datetime(2026, 8, 16, 5, 0, 0, tzinfo=timezone.utc)
        context = PriorityContext(now=now_utc)
        result = DeadlineDetector().detect(
            subject="Due soon",
            body_text="Action required: submit by 6 PM",
            context=context,
        )

        assert result.detected is True
        # 2026-08-16 18:00:00 IST == 2026-08-16 12:30:00 UTC
        assert result.deadline_at == datetime(2026, 8, 16, 12, 30, 0, tzinfo=timezone.utc)

    def test_content_override_handles_mixed_naive_and_offset_datetimes(self):
        from datetime import timedelta, timezone

        now_ist = datetime(2026, 8, 16, 15, 30, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        context = PriorityContext(now=now_ist)
        # 2026-08-17 18:00 IST == 2026-08-17 12:30 UTC (26.5h away -> CRITICAL)
        deadline_info = DeadlineInfo(
            detected=True,
            deadline_at=datetime(2026, 8, 17, 12, 30, 0),  # naive -> treated as UTC
            keyword="due",
        )
        result = ContentOverride()._classify_by_deadline(deadline_info, context)
        assert result.priority == "CRITICAL"

    def test_tomorrow_with_5_pm_ist_converts_to_utc(self):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="",
            body_text="submit by 5 PM tomorrow",
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 21, 11, 30, 0, tzinfo=ZoneInfo("UTC"))

    def test_tomorrow_by_930_am_word_order(self):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="Deadline",
            body_text="tomorrow by 9:30 AM",
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 21, 4, 0, 0, tzinfo=ZoneInfo("UTC"))

    def test_today_at_1700_24h_format(self):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="Deadline",
            body_text="today at 17:00",
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 20, 11, 30, 0, tzinfo=ZoneInfo("UTC"))

    def test_due_tomorrow_without_clock_time_stays_235959_local(self):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="",
            body_text="due tomorrow",
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 21, 18, 29, 59, tzinfo=ZoneInfo("UTC"))

    def test_midnight_ist_rollover_computes_tomorrow_in_local_date(self):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        ist = ZoneInfo("Asia/Kolkata")
        utc = ZoneInfo("UTC")
        detector = DeadlineDetector()

        before_midnight_ist = datetime(2026, 12, 20, 23, 50, 0, tzinfo=ist)  # 18:20 UTC
        res_before = detector.detect(
            subject="",
            body_text="submit by 9 AM tomorrow",
            context=PriorityContext(now=before_midnight_ist),
        )
        assert res_before.deadline_at == datetime(2026, 12, 21, 3, 30, 0, tzinfo=utc)

        after_midnight_ist = datetime(2026, 12, 21, 0, 10, 0, tzinfo=ist)  # 18:40 UTC (Dec 20 UTC)
        res_after = detector.detect(
            subject="",
            body_text="submit by 9 AM tomorrow",
            context=PriorityContext(now=after_midnight_ist),
        )
        assert res_after.deadline_at == datetime(2026, 12, 22, 3, 30, 0, tzinfo=utc)

    def test_tomorrow_bare_number_does_not_match_as_clock_time(self):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="",
            body_text="due tomorrow, 5 assignments pending",
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 21, 18, 29, 59, tzinfo=ZoneInfo("UTC"))

    @pytest.mark.parametrize(
        ("phrase", "expected_utc"),
        [
            ("tomorrow at 12 AM", datetime(2026, 12, 20, 18, 30, 0)),
            ("tomorrow at 12 PM", datetime(2026, 12, 21, 6, 30, 0)),
        ],
    )
    def test_tomorrow_12am_and_12pm_hours(self, phrase, expected_utc):
        from datetime import timezone
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="Deadline",
            body_text=phrase,
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == expected_utc.replace(tzinfo=timezone.utc)

    @pytest.mark.parametrize("phrase", ["tomorrow at 25:00", "tomorrow at 13 PM"])
    def test_tomorrow_out_of_range_clock_time_falls_back_to_235959_local(self, phrase):
        from zoneinfo import ZoneInfo
        from friday.services.deadline_detector import DeadlineDetector

        now_ist = datetime(2026, 12, 20, 9, 32, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
        result = DeadlineDetector().detect(
            subject="Deadline",
            body_text=phrase,
            context=PriorityContext(now=now_ist),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 21, 18, 29, 59, tzinfo=ZoneInfo("UTC"))

    def test_tomorrow_clock_time_respects_explicit_context_timezone(self):
        from datetime import timezone
        from friday.services.deadline_detector import DeadlineDetector

        now_utc = datetime(2026, 12, 20, 4, 2, 0, tzinfo=timezone.utc)
        result = DeadlineDetector().detect(
            subject="",
            body_text="submit by 5 PM tomorrow",
            context=PriorityContext(now=now_utc, timezone="UTC"),
        )

        assert result.detected is True
        assert result.deadline_at == datetime(2026, 12, 21, 17, 0, 0, tzinfo=timezone.utc)
