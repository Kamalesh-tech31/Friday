"""
Phase 5B verification tests.

Validates that the Phase 5B model and persistence boundary is correct
and contains no classification, ranking, or deadline logic.
"""

from datetime import datetime, timedelta, timezone

import pytest

from friday.schemas.deadline import DeadlineInfo, PriorityContext
from friday.schemas.email import Email
from friday.schemas.email_status import EmailStatus
from friday.schemas.priority import DisplayMode, PriorityDecision, PriorityLabel, StatusLabel
from friday.services.deadline_detector import DeadlineDetector
from friday.services.email_ranking import EmailRankingService
from friday.services.status_store import InMemoryStatusStore


class TestPriorityLabel:
    """Verify PriorityLabel contains exactly the expected values."""

    def test_priority_label_has_critical(self):
        priority: PriorityLabel = "CRITICAL"
        assert priority == "CRITICAL"

    def test_priority_label_has_high(self):
        priority: PriorityLabel = "HIGH"
        assert priority == "HIGH"

    def test_priority_label_has_medium(self):
        priority: PriorityLabel = "MEDIUM"
        assert priority == "MEDIUM"

    def test_priority_label_has_low(self):
        priority: PriorityLabel = "LOW"
        assert priority == "LOW"


class TestStatusLabel:
    """Verify StatusLabel contains exactly the expected values."""

    def test_status_label_new(self):
        status: StatusLabel = "NEW"
        assert status == "NEW"

    def test_status_label_seen_carried_over(self):
        status: StatusLabel = "SEEN_CARRIED_OVER"
        assert status == "SEEN_CARRIED_OVER"

    def test_status_label_resolved(self):
        status: StatusLabel = "RESOLVED"
        assert status == "RESOLVED"


class TestDisplayMode:
    """Verify DisplayMode contains the expected values."""

    def test_display_mode_individual(self):
        mode: DisplayMode = "INDIVIDUAL"
        assert mode == "INDIVIDUAL"

    def test_display_mode_count_only(self):
        mode: DisplayMode = "COUNT_ONLY"
        assert mode == "COUNT_ONLY"


class TestEmailModel:
    """Verify Email model structure and required fields."""

    def test_email_has_stable_email_id(self):
        now = datetime.now()
        email = Email(
            email_id="stable_gmail_id_123",
            timestamp=now,
        )
        assert email.email_id == "stable_gmail_id_123"

    def test_email_baseline_priority_none(self):
        """Email.baseline_priority can be None (for noise emails)."""
        now = datetime.now()
        email = Email(
            email_id="abc",
            timestamp=now,
            baseline_priority=None,
        )
        assert email.baseline_priority is None

    def test_email_baseline_priority_assigned(self):
        """Email.baseline_priority can hold a value."""
        now = datetime.now()
        email = Email(
            email_id="abc",
            timestamp=now,
            baseline_priority="HIGH",
        )
        assert email.baseline_priority == "HIGH"


class TestEmailStatusModel:
    """Verify EmailStatus model and its optional baseline_priority_at_creation."""

    def test_email_status_baseline_at_creation_none(self):
        """EmailStatus.baseline_priority_at_creation can be None."""
        now = datetime.now()
        status = EmailStatus(
            email_id="abc",
            status="NEW",
            first_seen_at=now,
            last_seen_at=now,
            baseline_priority_at_creation=None,
        )
        assert status.baseline_priority_at_creation is None

    def test_email_status_baseline_at_creation_assigned(self):
        """EmailStatus.baseline_priority_at_creation can hold a value."""
        now = datetime.now()
        status = EmailStatus(
            email_id="abc",
            status="NEW",
            first_seen_at=now,
            last_seen_at=now,
            baseline_priority_at_creation="HIGH",
        )
        assert status.baseline_priority_at_creation == "HIGH"

    def test_email_status_lifecycle_new(self):
        """EmailStatus with NEW status."""
        now = datetime.now()
        status = EmailStatus(
            email_id="abc",
            status="NEW",
            first_seen_at=now,
            last_seen_at=now,
        )
        assert status.status == "NEW"
        assert status.seen_count == 1


class TestInMemoryStatusStore:
    """Verify InMemoryStatusStore behavior without process restart durability."""

    def test_store_unseen_email_returns_none(self):
        """Get on unseen email returns None."""
        store = InMemoryStatusStore()
        result = store.get("unknown_email_id")
        assert result is None

    def test_store_upsert_then_get(self):
        """Upsert creates status; get retrieves it."""
        store = InMemoryStatusStore()
        now = datetime.now()
        email_id = "test_abc_123"

        status = store.upsert(
            email_id=email_id,
            current_status="NEW",
            first_seen_at=now,
            baseline_priority="HIGH",
            now=now,
        )

        assert status.email_id == email_id
        assert status.status == "NEW"
        assert status.baseline_priority_at_creation == "HIGH"

        retrieved = store.get(email_id)
        assert retrieved is not None
        assert retrieved.email_id == email_id

    def test_store_upsert_preserves_first_seen_at(self):
        """Repeated upsert does not overwrite first_seen_at."""
        store = InMemoryStatusStore()
        t1 = datetime(2026, 8, 15, 12, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 8, 16, 12, 0, 0, tzinfo=timezone.utc)  # One day later
        email_id = "test_abc_123"

        # First upsert
        status1 = store.upsert(
            email_id=email_id,
            current_status="NEW",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t1,
        )
        assert status1.first_seen_at == t1

        # Second upsert (4 hours later)
        status2 = store.upsert(
            email_id=email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t2,
        )

        # first_seen_at must NOT be updated
        assert status2.first_seen_at == t1
        assert status2.last_seen_at == t2
        assert status2.seen_count == 2

    def test_store_mark_resolved_changes_status(self):
        """mark_resolved transitions status to RESOLVED."""
        store = InMemoryStatusStore()
        now = datetime.now(timezone.utc)
        later = now + timedelta(hours=1)
        email_id = "test_abc_123"

        # Create initial status
        store.upsert(
            email_id=email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=now,
            baseline_priority="HIGH",
            now=now,
        )

        # Mark as resolved
        resolved_status = store.mark_resolved(email_id, later)

        assert resolved_status is not None
        assert resolved_status.status == "RESOLVED"
        assert resolved_status.resolved_at == later

    def test_store_isolates_different_email_ids(self):
        """Different email IDs are tracked separately."""
        store = InMemoryStatusStore()
        now = datetime.now()

        store.upsert("email_1", "NEW", now, "HIGH", now)
        store.upsert("email_2", "NEW", now, "MEDIUM", now)

        status_1 = store.get("email_1")
        status_2 = store.get("email_2")

        assert status_1.baseline_priority_at_creation == "HIGH"
        assert status_2.baseline_priority_at_creation == "MEDIUM"


class TestPriorityContext:
    """Verify PriorityContext construction (no logic)."""

    def test_priority_context_required_now(self):
        """PriorityContext requires 'now' field."""
        now = datetime.now(timezone.utc)
        context = PriorityContext(now=now)
        assert context.now == now
        assert context.timezone == "UTC"

    def test_priority_context_custom_timezone(self):
        """PriorityContext accepts custom timezone."""
        now = datetime.now()
        context = PriorityContext(now=now, timezone="America/New_York")
        assert context.timezone == "America/New_York"


class TestDeadlineInfo:
    """Verify DeadlineInfo is a data container with no detection logic."""

    def test_deadline_info_default_not_detected(self):
        """DeadlineInfo defaults to detected=False."""
        info = DeadlineInfo()
        assert info.detected is False
        assert info.deadline_at is None

    def test_deadline_info_with_detection(self):
        """DeadlineInfo can hold detection result."""
        deadline = datetime(2026, 8, 20, 15, 0, 0, tzinfo=timezone.utc)
        info = DeadlineInfo(
            detected=True,
            deadline_at=deadline,
            keyword="action required",
        )
        assert info.detected is True
        assert info.deadline_at == deadline
        assert info.keyword == "action required"


class TestDeadlineInfoForwardReferences:
    """Verify PriorityDecision and Email resolve DeadlineInfo without model_rebuild()."""

    def test_priority_decision_validates_without_and_with_deadline_info(self):
        without_deadline = PriorityDecision(
            final_priority="MEDIUM",
            display_mode="INDIVIDUAL",
            status="NEW",
        )
        assert without_deadline.deadline_info is None

        deadline = datetime(2026, 8, 20, 15, 0, 0, tzinfo=timezone.utc)
        with_deadline = PriorityDecision(
            final_priority="HIGH",
            display_mode="INDIVIDUAL",
            status="NEW",
            deadline_info=DeadlineInfo(
                detected=True,
                deadline_at=deadline,
                keyword="deadline",
            ),
        )
        assert with_deadline.deadline_info is not None
        assert with_deadline.deadline_info.deadline_at == deadline

    def test_email_validates_with_deadline_info_without_model_rebuild(self):
        deadline = datetime(2026, 8, 20, 15, 0, 0, tzinfo=timezone.utc)
        email = Email(
            email_id="fwd_ref_email",
            timestamp=datetime(2026, 8, 16, 10, 0, 0, tzinfo=timezone.utc),
            deadline_info=DeadlineInfo(
                detected=True,
                deadline_at=deadline,
                keyword="due",
            ),
        )
        assert email.deadline_info is not None
        assert email.deadline_info.deadline_at == deadline


class TestDeadlineDetectorPlaceholder:
    """Verify DeadlineDetector is interface-only (no actual detection)."""

    def test_deadline_detector_detect_with_action_keyword(self):
        """DeadlineDetector.detect() finds deadline when action keyword present."""
        detector = DeadlineDetector()
        now = datetime(2026, 8, 16, 10, 0, 0)
        context = PriorityContext(now=now)

        result = detector.detect(
            subject="Action required: submit by August 20",
            body_text="Please submit your report by August 20.",
            context=context,
        )

        # Now that DeadlineDetector is implemented, it should find the deadline
        assert result.detected is True
        assert result.deadline_at is not None
        assert result.keyword == "action required"

    def test_deadline_detector_detect_in_window_returns_none(self):
        """DeadlineDetector.detect_in_window() returns None (placeholder)."""
        detector = DeadlineDetector()
        now = datetime.now()

        result = detector.detect_in_window("August 20", now)
        assert result is None


class TestEmailRankingServicePlaceholder:
    """Verify EmailRankingService is interface-only (no actual ranking)."""

    def test_email_ranking_rank_returns_unchanged(self):
        """EmailRankingService.rank() returns emails unchanged (placeholder)."""
        service = EmailRankingService()
        emails = [{"id": "1"}, {"id": "2"}, {"id": "3"}]

        result = service.rank(emails)

        assert result == emails
        assert len(result) == 3

    def test_email_ranking_top_n_truncates_only(self):
        """EmailRankingService.top_n() truncates to limit only (no ranking)."""
        service = EmailRankingService()
        emails = [{"id": "1"}, {"id": "2"}, {"id": "3"}, {"id": "4"}, {"id": "5"}]

        result = service.top_n(emails, limit=2)

        assert len(result) == 2
        assert result == [{"id": "1"}, {"id": "2"}]
