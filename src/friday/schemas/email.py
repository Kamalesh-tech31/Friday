from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from friday.schemas.deadline import DeadlineInfo


class Email(BaseModel):
    """Normalized email model used by deterministic priority evaluation."""

    email_id: str = Field(..., description="Stable provider ID, e.g., Gmail message ID")
    thread_id: str = ""

    sender_email: str = ""
    sender_domain: Optional[str] = None

    recipients: list[str] = []

    subject: str = ""
    body_text: str = ""
    snippet: str = ""

    timestamp: datetime
    is_read: bool = False
    labels: list[str] = []

    has_unsubscribe_link: Optional[bool] = None
    is_bulk_platform: Optional[bool] = None

    baseline_priority: Optional[str] = None
    baseline_source: Optional[str] = None
    final_priority: Optional[str] = None
    status: Optional[str] = None
    display_mode: Optional[str] = None
    confidence_factors: list[str] = []
    deadline_info: Optional["DeadlineInfo"] = None
    escalation_reason: Optional[str] = None


Email.model_rebuild()
