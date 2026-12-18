from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel

StatusValue = Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]


class EmailStatus(BaseModel):
    """Persistent status lifecycle for an email across refreshes."""

    email_id: str
    status: StatusValue
    first_seen_at: datetime
    last_seen_at: datetime
    resolved_at: Optional[datetime] = None
    seen_count: int = 1
    escalated_at: Optional[datetime] = None
    escalation_reason: Optional[str] = None
    days_unresolved: Optional[int] = None
    baseline_priority_at_creation: Optional[str] = None
