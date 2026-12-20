from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel

from friday.schemas.deadline import UtcDatetime

StatusValue = Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]


class EmailStatus(BaseModel):
    """Persistent status lifecycle for an email across refreshes."""

    email_id: str
    status: StatusValue
    first_seen_at: UtcDatetime
    last_seen_at: UtcDatetime
    resolved_at: Optional[UtcDatetime] = None
    seen_count: int = 1
    escalated_at: Optional[UtcDatetime] = None
    escalation_reason: Optional[str] = None
    days_unresolved: Optional[int] = None
    baseline_priority_at_creation: Optional[str] = None
