from datetime import datetime, timedelta, timezone

import pytest

from friday.schemas.deadline import PriorityContext
from friday.schemas.email import Email
from friday.services.status_escalation import step_four_status_and_escalation
from friday.services.status_store import InMemoryStatusStore


class TestPhase5FStatusTracking:
    def test_new_email_receives_new_status(self):
        now = datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc)
        email = Email(
            email_id="new-001",
            timestamp=now,
            subject="New email",
            body_text="Hello",
        )
        store = InMemoryStatusStore()

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=now),
            status_store=store,
        )

        assert final_priority == "MEDIUM"
        assert escalation_reason is None

        status = store.get(email.email_id)
        assert status is not None
        assert status.status == "NEW"
        assert status.first_seen_at == now

    def test_existing_unresolved_email_becomes_seen_carried_over(self):
        t1 = datetime(2026, 8, 15, 9, 0, 0, tzinfo=timezone.utc)
        t2 = datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc)
        email = Email(
            email_id="carry-001",
            timestamp=t2,
            subject="Follow-up",
            body_text="Still waiting",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="NEW",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t1,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "MEDIUM"
        assert escalation_reason is None

        status = store.get(email.email_id)
        assert status is not None
        assert status.status == "SEEN_CARRIED_OVER"
        assert status.first_seen_at == t1

    def test_existing_resolved_email_stays_resolved(self):
        t1 = datetime(2026, 8, 10, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="resolved-001",
            timestamp=t2,
            subject="Resolved",
            body_text="Already handled",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="RESOLVED",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t1,
        )
        store.mark_resolved(email.email_id, t1)

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "MEDIUM"
        assert escalation_reason is None

        status = store.get(email.email_id)
        assert status is not None
        assert status.status == "RESOLVED"

    def test_high_baseline_medium_current_two_days_escalates_to_high(self):
        t1 = datetime(2026, 8, 14, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="vip-002",
            timestamp=t2,
            subject="Follow-up",
            body_text="Still pending",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "HIGH"
        assert escalation_reason is not None
        assert "2 days" in escalation_reason

    def test_high_baseline_high_current_two_days_escalates_to_critical(self):
        t1 = datetime(2026, 8, 14, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="vip-003",
            timestamp=t2,
            subject="Follow-up",
            body_text="Still pending",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="HIGH",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "CRITICAL"
        assert escalation_reason is not None

    def test_high_baseline_critical_current_remains_critical(self):
        t1 = datetime(2026, 8, 14, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="vip-004",
            timestamp=t2,
            subject="Already critical",
            body_text="Still critical",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="CRITICAL",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "CRITICAL"
        assert escalation_reason is None

    def test_medium_baseline_high_current_does_not_escalate(self):
        t1 = datetime(2026, 8, 5, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="nonvip-001",
            timestamp=t2,
            subject="Follow-up",
            body_text="Still pending",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="MEDIUM",
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="MEDIUM",
            current_priority="HIGH",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "HIGH"
        assert escalation_reason is None

    def test_none_baseline_low_current_does_not_escalate(self):
        t1 = datetime(2026, 8, 1, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="noise-001",
            timestamp=t2,
            subject="Newsletter",
            body_text="Low priority update",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority=None,
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority=None,
            current_priority="LOW",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "LOW"
        assert escalation_reason is None

    def test_low_noise_email_never_escalates(self):
        t1 = datetime(2026, 8, 1, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="noise-002",
            timestamp=t2,
            subject="Low-stakes newsletter",
            body_text="No action required",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority=None,
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority=None,
            current_priority="LOW",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "LOW"
        assert escalation_reason is None

    def test_exactly_two_day_boundary_escalates(self):
        t1 = datetime(2026, 8, 14, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="boundary-001",
            timestamp=t2,
            subject="Boundary",
            body_text="Still pending",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "HIGH"
        assert escalation_reason is not None

    def test_less_than_two_days_does_not_escalate(self):
        t1 = datetime(2026, 8, 15, 10, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="boundary-002",
            timestamp=t2,
            subject="Boundary",
            body_text="Still pending",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t2,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "MEDIUM"
        assert escalation_reason is None

    def test_stable_email_id_persists_status_across_refreshes(self):
        t1 = datetime(2026, 8, 10, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="stable-001",
            timestamp=t2,
            subject="Refresh",
            body_text="Again",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="NEW",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t1,
        )

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="HIGH",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "CRITICAL"
        assert escalation_reason is not None

        status = store.get(email.email_id)
        assert status is not None
        assert status.email_id == "stable-001"
        assert status.status == "SEEN_CARRIED_OVER"

    def test_resolved_status_prevents_escalation(self):
        t1 = datetime(2026, 8, 1, 9, 0, 0)
        t2 = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="resolved-002",
            timestamp=t2,
            subject="Done",
            body_text="Completed",
        )
        store = InMemoryStatusStore()
        store.upsert(
            email_id=email.email_id,
            current_status="RESOLVED",
            first_seen_at=t1,
            baseline_priority="HIGH",
            now=t1,
        )
        store.mark_resolved(email.email_id, t1)

        final_priority, escalation_reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2),
            status_store=store,
        )

        assert final_priority == "MEDIUM"
        assert escalation_reason is None

    def test_deterministic_behavior_with_fixed_context(self):
        now = datetime(2026, 8, 16, 9, 0, 0)
        email = Email(
            email_id="deterministic-001",
            timestamp=now,
            subject="Follow-up",
            body_text="Pending",
        )
        store = InMemoryStatusStore()
        context = PriorityContext(now=now)

        first = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=context,
            status_store=store,
        )
        second = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=context,
            status_store=store,
        )

        assert first == second
        assert first[0] == "MEDIUM"

    def test_multiple_emails_do_not_share_status(self):
        now = datetime(2026, 8, 16, 9, 0, 0)
        store = InMemoryStatusStore()

        e1 = Email(email_id="multi-001", timestamp=now, subject="One", body_text="One")
        e2 = Email(email_id="multi-002", timestamp=now, subject="Two", body_text="Two")

        step_four_status_and_escalation(
            email=e1,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=now),
            status_store=store,
        )
        step_four_status_and_escalation(
            email=e2,
            baseline_priority="HIGH",
            current_priority="HIGH",
            context=PriorityContext(now=now),
            status_store=store,
        )

        assert store.get("multi-001").status == "NEW"
        assert store.get("multi-002").status == "NEW"
        assert store.get("multi-001") is not store.get("multi-002")


class TestStatusStoreDirectContract:
    def test_get_after_upsert(self):
        store = InMemoryStatusStore()
        status = store.upsert(
            email_id="store-001",
            current_status="NEW",
            first_seen_at=datetime(2026, 8, 15, 9, 0, 0),
            baseline_priority="HIGH",
            now=datetime(2026, 8, 15, 9, 0, 0),
        )

        stored = store.get("store-001")
        assert stored is not None
        assert stored.email_id == status.email_id
        assert stored.status == "NEW"

    def test_upsert_updates_existing_entry(self):
        store = InMemoryStatusStore()
        first = store.upsert(
            email_id="store-002",
            current_status="NEW",
            first_seen_at=datetime(2026, 8, 15, 9, 0, 0),
            baseline_priority="HIGH",
            now=datetime(2026, 8, 15, 9, 0, 0),
        )
        second = store.upsert(
            email_id="store-002",
            current_status="SEEN_CARRIED_OVER",
            first_seen_at=first.first_seen_at,
            baseline_priority="HIGH",
            now=datetime(2026, 8, 16, 9, 0, 0),
        )

        assert second.status == "SEEN_CARRIED_OVER"
        assert second.seen_count == 2

    def test_mark_resolved_sets_resolution_state(self):
        store = InMemoryStatusStore()
        store.upsert(
            email_id="store-003",
            current_status="NEW",
            first_seen_at=datetime(2026, 8, 15, 9, 0, 0),
            baseline_priority="HIGH",
            now=datetime(2026, 8, 15, 9, 0, 0),
        )

        updated = store.mark_resolved("store-003", datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc))

        assert updated is not None
        assert updated.status == "RESOLVED"
        assert updated.resolved_at == datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc)

    def test_status_escalation_handles_mixed_naive_and_offset_datetimes(self):
        store = InMemoryStatusStore()
        email = Email(
            email_id="mixed-tz-001",
            timestamp=datetime(2026, 8, 15, 9, 0, 0),
            subject="VIP follow-up",
            body_text="Still pending",
        )
        t1_naive = datetime(2026, 8, 14, 9, 0, 0)
        store.upsert(email.email_id, "NEW", t1_naive, "HIGH", t1_naive)
        t2_offset = datetime(2026, 8, 16, 15, 0, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))

        final_priority, reason = step_four_status_and_escalation(
            email=email,
            baseline_priority="HIGH",
            current_priority="MEDIUM",
            context=PriorityContext(now=t2_offset),
            status_store=store,
        )

        status = store.get(email.email_id)
        assert final_priority == "HIGH"
        assert reason is not None
        assert status is not None
        assert status.first_seen_at.utcoffset() == timedelta(0)
        assert status.last_seen_at.utcoffset() == timedelta(0)
        assert status.escalated_at is not None
        assert status.escalated_at.utcoffset() == timedelta(0)

    def test_missing_email_id_returns_none(self):
        store = InMemoryStatusStore()
        assert store.get("missing-001") is None

    def test_independent_email_ids_dont_share_state(self):
        store = InMemoryStatusStore()
        store.upsert(
            email_id="independent-001",
            current_status="NEW",
            first_seen_at=datetime(2026, 8, 15, 9, 0, 0),
            baseline_priority="HIGH",
            now=datetime(2026, 8, 15, 9, 0, 0),
        )
        store.upsert(
            email_id="independent-002",
            current_status="NEW",
            first_seen_at=datetime(2026, 8, 15, 9, 0, 0),
            baseline_priority="MEDIUM",
            now=datetime(2026, 8, 15, 9, 0, 0),
        )

        assert store.get("independent-001").email_id == "independent-001"
        assert store.get("independent-002").email_id == "independent-002"
        assert store.get("independent-001") is not store.get("independent-002")
