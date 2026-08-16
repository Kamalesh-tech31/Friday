from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DeadlineInfo(BaseModel):
    """Structured deadline detection result."""

    detected: bool = False
    deadline_at: Optional[datetime] = None
    keyword: Optional[str] = None
    distance_in_words: Optional[int] = None
    raw_text: Optional[str] = None


class PriorityContext(BaseModel):
    """Context for deterministic email priority evaluation."""

    now: datetime
    timezone: str = "UTC"
