from datetime import datetime

from friday.schemas.deadline import DeadlineInfo, PriorityContext
from friday.schemas.email import Email
from friday.services.email_ranking import EmailRankingService


def make_email(email_id: str, priority: str, *, display_mode: str = "INDIVIDUAL", deadline: datetime | None = None, deadline_detected: bool = False) -> Email:
    return Email(
        email_id=email_id,
        timestamp=datetime(2026, 8, 16, 9, 0, 0),
        subject=f"Email {email_id}",
        body_text="Body",
        final_priority=priority,
        display_mode=display_mode,
        deadline_info=(
            DeadlineInfo(detected=deadline_detected, deadline_at=deadline) if deadline_detected else None
        ),
    )


class TestPhase5GDeliveryRanking:
    def test_critical_before_high(self):
        critical = make_email("c1", "CRITICAL", deadline_detected=True, deadline=datetime(2026, 8, 16, 18, 0, 0))
        high = make_email("h1", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 18, 0, 0))

        ranked, low_count = EmailRankingService().rank_for_delivery([high, critical])

        assert [email.email_id for email in ranked] == ["c1", "h1"]
        assert low_count == 0

    def test_high_before_medium(self):
        high = make_email("h1", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 18, 0, 0))
        medium = make_email("m1", "MEDIUM", deadline_detected=True, deadline=datetime(2026, 8, 20, 18, 0, 0))

        ranked, low_count = EmailRankingService().rank_for_delivery([medium, high])

        assert [email.email_id for email in ranked] == ["h1", "m1"]
        assert low_count == 0

    def test_deadline_proximity_within_same_tier(self):
        later = make_email("later", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 18, 9, 0, 0))
        earlier = make_email("earlier", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))

        ranked, _ = EmailRankingService().rank_for_delivery([later, earlier])

        assert [email.email_id for email in ranked] == ["earlier", "later"]

    def test_detected_deadline_ranks_ahead_of_no_deadline(self):
        no_deadline = make_email("no-deadline", "HIGH")
        with_deadline = make_email("with-deadline", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))

        ranked, _ = EmailRankingService().rank_for_delivery([no_deadline, with_deadline])

        assert [email.email_id for email in ranked] == ["with-deadline", "no-deadline"]

    def test_low_excluded_from_dashboard_and_counted_separately(self):
        low = make_email("low1", "LOW", display_mode="COUNT_ONLY")
        medium = make_email("m1", "MEDIUM")

        ranked, low_count = EmailRankingService().rank_for_delivery([low, medium])

        assert [email.email_id for email in ranked] == ["m1"]
        assert low_count == 1

    def test_exactly_ten_item_limit(self):
        emails = [make_email(f"e{i:02d}", "HIGH") for i in range(12)]

        ranked, _ = EmailRankingService().rank_for_delivery(emails, max_display=10)

        assert len(ranked) == 10
        assert [email.email_id for email in ranked[:3]] == ["e00", "e01", "e02"]
        assert [email.email_id for email in ranked[-3:]] == ["e07", "e08", "e09"]

    def test_fewer_than_ten_emails_returns_all(self):
        emails = [make_email("e1", "MEDIUM"), make_email("e2", "HIGH")]

        ranked, _ = EmailRankingService().rank_for_delivery(emails)

        assert [email.email_id for email in ranked] == ["e2", "e1"]

    def test_mixed_priority_and_deadline_combinations(self):
        emails = [
            make_email("m-no-deadline", "MEDIUM"),
            make_email("h-soon", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 16, 12, 0, 0)),
            make_email("c-later", "CRITICAL", deadline_detected=True, deadline=datetime(2026, 8, 17, 10, 0, 0)),
            make_email("h-later", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 10, 0, 0)),
        ]

        ranked, _ = EmailRankingService().rank_for_delivery(emails)

        assert [email.email_id for email in ranked] == ["c-later", "h-soon", "h-later", "m-no-deadline"]

    def test_deterministic_ordering_same_input_same_result(self):
        emails = [
            make_email("m2", "MEDIUM"),
            make_email("h2", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0)),
            make_email("h1", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 16, 9, 0, 0)),
        ]

        first_ranked, _ = EmailRankingService().rank_for_delivery(emails)
        second_ranked, _ = EmailRankingService().rank_for_delivery(list(reversed(emails)))

        assert [email.email_id for email in first_ranked] == ["h1", "h2", "m2"]
        assert [email.email_id for email in second_ranked] == ["h1", "h2", "m2"]

    def test_tie_breaker_uses_email_id(self):
        a = make_email("a", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))
        b = make_email("b", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))

        ranked, _ = EmailRankingService().rank_for_delivery([b, a])

        assert [email.email_id for email in ranked] == ["a", "b"]

    def test_empty_input(self):
        ranked, low_count = EmailRankingService().rank_for_delivery([])

        assert ranked == []
        assert low_count == 0

    def test_all_low_input(self):
        emails = [
            make_email("low1", "LOW", display_mode="COUNT_ONLY"),
            make_email("low2", "LOW", display_mode="COUNT_ONLY"),
        ]

        ranked, low_count = EmailRankingService().rank_for_delivery(emails)

        assert ranked == []
        assert low_count == 2

    def test_multiple_emails_identical_priority_and_deadline(self):
        a = make_email("a", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))
        b = make_email("b", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))
        c = make_email("c", "HIGH", deadline_detected=True, deadline=datetime(2026, 8, 17, 9, 0, 0))

        ranked, _ = EmailRankingService().rank_for_delivery([c, a, b])

        assert [email.email_id for email in ranked] == ["a", "b", "c"]

    def test_already_classified_emails_are_not_reclassified(self):
        the_email = Email(
            email_id="classified-1",
            timestamp=datetime(2026, 8, 16, 9, 0, 0),
            subject="Action required by 2026-08-17",
            body_text="Please respond by August 17",
            final_priority="HIGH",
            display_mode="INDIVIDUAL",
            deadline_info=DeadlineInfo(detected=True, deadline_at=datetime(2026, 8, 17, 9, 0, 0)),
        )

        ranked, _ = EmailRankingService().rank_for_delivery([the_email])

        assert [email.email_id for email in ranked] == ["classified-1"]
        assert ranked[0].final_priority == "HIGH"
        assert ranked[0].display_mode == "INDIVIDUAL"

    def test_utc_max_sentinel_and_mixed_deadline_timezones_rank_without_type_error(self):
        from datetime import timedelta, timezone

        no_deadline = make_email("no-deadline", "HIGH")
        ist_deadline = Email(
            email_id="ist-earlier",
            timestamp=datetime(2026, 8, 16, 9, 0, 0, tzinfo=timezone.utc),
            final_priority="HIGH",
            display_mode="INDIVIDUAL",
            deadline_info=DeadlineInfo(
                detected=True,
                # 17:00 IST == 11:30 UTC (earlier than 12:00 UTC)
                deadline_at=datetime(2026, 8, 17, 17, 0, 0, tzinfo=timezone(timedelta(hours=5, minutes=30))),
            ),
        )
        utc_deadline = make_email(
            "utc-later",
            "HIGH",
            deadline_detected=True,
            deadline=datetime(2026, 8, 17, 12, 0, 0, tzinfo=timezone.utc),
        )

        service = EmailRankingService()
        assert service._deadline_sort_value(no_deadline) == datetime.max.replace(tzinfo=timezone.utc)

        ranked, _ = service.rank_for_delivery([no_deadline, utc_deadline, ist_deadline])
        assert [email.email_id for email in ranked] == ["ist-earlier", "utc-later", "no-deadline"]
