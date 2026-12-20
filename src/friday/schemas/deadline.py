from datetime import datetime, timezone
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel


def ensure_utc(value: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC (naive values treated as UTC)."""
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(ensure_utc)]


class DeadlineInfo(BaseModel):
    """Structured deadline detection result."""

    detected: bool = False
    deadline_at: Optional[UtcDatetime] = None
    keyword: Optional[str] = None
    distance_in_words: Optional[int] = None
    raw_text: Optional[str] = None


class PriorityContext(BaseModel):
    """Context for deterministic email priority evaluation."""

    now: UtcDatetime
    timezone: str = "UTC"
