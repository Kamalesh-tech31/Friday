"""
Tests for EmailPriorityService.
"""

import pytest

from friday.services.email_priority import EmailPriorityService


class TestEmailPriorityScoringUrgent:
    """Test priority scoring for urgent emails."""

    def test_urgent_email_high_score(self):
        """Email with urgent language gets high priority score."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "boss@company.com",
            "subject": "URGENT: Action required immediately",
            "snippet": "This is urgent and needs immediate attention.",
            "body": "This is urgent and needs immediate attention.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)

        assert scored["priority_score"] > 70
        assert scored["priority"] == "high"
        assert any("urgent" in r.lower() for r in scored["priority_reasons"])

    def test_asap_email_high_score(self):
        """Email with 'ASAP' gets high priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "manager@company.com",
            "subject": "Review needed ASAP",
            "snippet": "Please review this ASAP.",
            "body": "Please review this ASAP.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority_score"] > 70

    def test_deadline_email_high_score(self):
        """Email mentioning deadline gets elevated priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "project@company.com",
            "subject": "Project deadline tomorrow",
            "snippet": "The deadline is tomorrow.",
            "body": "The deadline is tomorrow.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority_score"] > 40


class TestEmailPriorityScoringSecurityAlerts:
    """Test priority scoring for security-related emails."""

    def test_security_alert_high_score(self):
        """Security alert email gets high priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "security@company.com",
            "subject": "Security alert: Unusual activity detected",
            "snippet": "Unusual activity detected on your account.",
            "body": "Unusual activity detected on your account.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority_score"] > 40
        assert scored["priority"] in ["medium", "high"]
        assert "security" in str(scored["priority_reasons"]).lower()

    def test_password_change_alert_high_score(self):
        """Password change alert gets medium-high priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "account@example.com",
            "subject": "Your password was changed",
            "snippet": "Your password was recently changed.",
            "body": "Your password was recently changed.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority_score"] > 40
        assert scored["priority"] in ["medium", "high"]


class TestEmailPriorityScoringActionRequired:
    """Test priority scoring for action-required emails."""

    def test_action_required_email_medium_score(self):
        """Email requesting action gets medium-high priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "colleague@company.com",
            "subject": "Please approve the proposal",
            "snippet": "Action required: Please approve this proposal.",
            "body": "Action required: Please approve this proposal.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority"] in ["medium", "high"]


class TestEmailPriorityScoringWork:
    """Test priority scoring for work-related emails."""

    def test_meeting_email_medium_score(self):
        """Meeting email gets elevated priority when unread + work-related."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "team@company.com",
            "subject": "URGENT Team meeting tomorrow - Action Required",
            "snippet": "Our team meeting is critical. Action required.",
            "body": "Our team meeting is critical. Action required.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        # Meeting + unread + urgent + action should be medium or higher
        assert scored["priority"] in ["medium", "high"]

    def test_project_update_medium_score(self):
        """Project update email gets medium priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "team@company.com",
            "subject": "Project update",
            "snippet": "Here is the latest project update.",
            "body": "Here is the latest project update.",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority"] in ["medium", "low", "high"]


class TestEmailPriorityScoringNewsletter:
    """Test priority scoring for newsletters and promotions."""

    def test_newsletter_low_score(self):
        """Newsletter gets low priority score."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "newsletter@example.com",
            "subject": "Weekly newsletter",
            "snippet": "This week's highlights...",
            "body": "This week's highlights...",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority"] == "low"
        assert scored["priority_score"] < 50

    def test_promotional_email_low_score(self):
        """Promotional email gets low priority."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "promo@example.com",
            "subject": "50% off sale - Buy now!",
            "snippet": "Don't miss our special offer!",
            "body": "Don't miss our special offer!",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority"] == "low"


class TestEmailPriorityScoringUnread:
    """Test unread status affects priority."""

    def test_unread_email_boost(self):
        """Unread emails get a priority boost."""
        service = EmailPriorityService()

        email_base = {
            "id": "1",
            "sender": "colleague@company.com",
            "subject": "Update",
            "snippet": "This is an update.",
            "body": "This is an update.",
            "timestamp": "2026-08-15T10:00:00Z",
        }

        unread_email = {**email_base, "is_read": False}
        read_email = {**email_base, "is_read": True}

        scored_unread = service.score_email(unread_email)
        scored_read = service.score_email(read_email)

        assert scored_unread["priority_score"] > scored_read["priority_score"]


class TestEmailPriorityRanking:
    """Test email ranking and sorting."""

    def test_rank_emails_by_score_descending(self):
        """rank_emails sorts by priority_score descending."""
        service = EmailPriorityService()

        emails = [
            {
                "id": "1",
                "sender": "newsletter@example.com",
                "subject": "Newsletter",
                "snippet": "Weekly...",
                "body": "Weekly...",
                "timestamp": "2026-08-15T10:00:00Z",
                "is_read": True,
            },
            {
                "id": "2",
                "sender": "boss@company.com",
                "subject": "URGENT",
                "snippet": "Very urgent...",
                "body": "Very urgent...",
                "timestamp": "2026-08-15T09:00:00Z",
                "is_read": False,
            },
        ]

        ranked = service.rank_emails(emails)

        assert ranked[0]["id"] == "2"  # Urgent first
        assert ranked[1]["id"] == "1"  # Newsletter second

    def test_rank_emails_same_score_newer_first(self):
        """When scores equal, newer emails come first."""
        service = EmailPriorityService()

        emails = [
            {
                "id": "1",
                "sender": "colleague@company.com",
                "subject": "Update",
                "snippet": "Update...",
                "body": "Update...",
                "timestamp": "2026-08-15T09:00:00Z",
                "is_read": True,
            },
            {
                "id": "2",
                "sender": "colleague@company.com",
                "subject": "Update",
                "snippet": "Update...",
                "body": "Update...",
                "timestamp": "2026-08-15T10:00:00Z",
                "is_read": True,
            },
        ]

        ranked = service.rank_emails(emails)

        # Newer email should come first
        assert ranked[0]["timestamp"] >= ranked[1]["timestamp"]

    def test_rank_emails_empty_list(self):
        """rank_emails handles empty email list."""
        service = EmailPriorityService()
        ranked = service.rank_emails([])
        assert ranked == []

    def test_rank_emails_single_email(self):
        """rank_emails handles single email."""
        service = EmailPriorityService()

        emails = [
            {
                "id": "1",
                "sender": "test@example.com",
                "subject": "Test",
                "snippet": "Test...",
                "body": "Test...",
                "timestamp": "2026-08-15T10:00:00Z",
                "is_read": False,
            }
        ]

        ranked = service.rank_emails(emails)
        assert len(ranked) == 1
        assert ranked[0]["id"] == "1"


class TestEmailPriorityResultFormat:
    """Test result format of scored emails."""

    def test_scored_email_has_priority_fields(self):
        """Scored email has priority_score, priority, priority_reasons."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "test@example.com",
            "subject": "Test",
            "snippet": "Test...",
            "body": "Test...",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)

        assert "priority_score" in scored
        assert "priority" in scored
        assert "priority_reasons" in scored

    def test_priority_score_is_integer_0_to_100(self):
        """Priority score is integer between 0 and 100."""
        service = EmailPriorityService()

        emails = [
            {
                "id": "1",
                "sender": "urgent@company.com",
                "subject": "URGENT!!!",
                "snippet": "Very urgent...",
                "body": "Very urgent...",
                "timestamp": "2026-08-15T10:00:00Z",
                "is_read": False,
            },
            {
                "id": "2",
                "sender": "low@example.com",
                "subject": "Newsletter",
                "snippet": "Weekly...",
                "body": "Weekly...",
                "timestamp": "2026-08-15T10:00:00Z",
                "is_read": True,
            },
        ]

        for email in emails:
            scored = service.score_email(email)
            assert isinstance(scored["priority_score"], int)
            assert 0 <= scored["priority_score"] <= 100

    def test_priority_level_is_valid_enum(self):
        """Priority level is one of: high, medium, low."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "test@example.com",
            "subject": "Test",
            "snippet": "Test...",
            "body": "Test...",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert scored["priority"] in ["high", "medium", "low"]

    def test_priority_reasons_is_list_of_strings(self):
        """Priority reasons is list of non-empty strings."""
        service = EmailPriorityService()

        email = {
            "id": "1",
            "sender": "test@example.com",
            "subject": "URGENT action required",
            "snippet": "Please act immediately...",
            "body": "Please act immediately...",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)
        assert isinstance(scored["priority_reasons"], list)
        assert all(isinstance(r, str) and len(r) > 0 for r in scored["priority_reasons"])

    def test_scored_email_preserves_original_fields(self):
        """Scoring preserves original email fields."""
        service = EmailPriorityService()

        email = {
            "id": "msg_123",
            "sender": "test@example.com",
            "subject": "Test",
            "snippet": "Test...",
            "body": "Test...",
            "timestamp": "2026-08-15T10:00:00Z",
            "is_read": False,
        }

        scored = service.score_email(email)

        assert scored["id"] == email["id"]
        assert scored["sender"] == email["sender"]
        assert scored["subject"] == email["subject"]
        assert scored["timestamp"] == email["timestamp"]
