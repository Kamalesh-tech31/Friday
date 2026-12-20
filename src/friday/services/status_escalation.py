from __future__ import annotations

from typing import Optional

from friday.schemas.deadline import PriorityContext, ensure_utc
from friday.schemas.email import Email
from friday.services.status_store import StatusStore


def step_four_status_and_escalation(
    email: Email,
    baseline_priority: Optional[str],
    current_priority: str,
    context: PriorityContext,
    status_store: StatusStore,
) -> tuple[str, Optional[str]]:
    """
    Apply status tracking and stale escalation using the persistent StatusStore boundary.

    Rules:
    - first refresh for email_id => NEW
    - existing unresolved email => SEEN_CARRIED_OVER
    - existing resolved email => RESOLVED
    - stale escalation only if baseline_priority == "HIGH" and status == SEEN_CARRIED_OVER
    - escalation eligibility uses baseline_priority, not current_priority
    """
    now_utc = ensure_utc(context.now)
    existing_status = status_store.get(email.email_id)

    if existing_status is None:
        computed_status = "NEW"
        first_seen_at = now_utc
    elif existing_status.status == "RESOLVED":
        computed_status = "RESOLVED"
        first_seen_at = ensure_utc(existing_status.first_seen_at)
    else:
        computed_status = "SEEN_CARRIED_OVER"
        first_seen_at = ensure_utc(existing_status.first_seen_at)

    updated_status = status_store.upsert(
        email_id=email.email_id,
        current_status=computed_status,
        first_seen_at=first_seen_at,
        baseline_priority=baseline_priority,
        now=now_utc,
    )

    days_unresolved = max(0, (now_utc - ensure_utc(updated_status.first_seen_at)).days)
    updated_status.days_unresolved = days_unresolved

    final_priority = current_priority
    escalation_reason: Optional[str] = None

    if (
        baseline_priority == "HIGH"
        and computed_status == "SEEN_CARRIED_OVER"
        and current_priority != "CRITICAL"
    ):
        if days_unresolved >= 2:
            if current_priority == "MEDIUM":
                final_priority = "HIGH"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"
            elif current_priority == "HIGH":
                final_priority = "CRITICAL"
                escalation_reason = f"Stale VIP ({days_unresolved} days unresolved)"

    updated_status.days_unresolved = days_unresolved

    if escalation_reason is not None:
        updated_status.escalated_at = now_utc
        updated_status.escalation_reason = escalation_reason
    else:
        updated_status.escalation_reason = None

    return final_priority, escalation_reason
