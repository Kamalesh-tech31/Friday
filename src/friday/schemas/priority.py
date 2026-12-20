from typing import Literal, Optional

from pydantic import BaseModel

from friday.schemas.deadline import DeadlineInfo

PriorityLabel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
StatusLabel = Literal["NEW", "SEEN_CARRIED_OVER", "RESOLVED"]
DisplayMode = Literal["INDIVIDUAL", "COUNT_ONLY"]
BaselineSourceType = Literal[
    "vip_domain",
    "vip_sender",
    "recruiter",
    "coding_platform",
    "default",
]


class PriorityDecision(BaseModel):
    """Deterministic priority outcome for a single email."""

    baseline_priority: Optional[PriorityLabel] = None
    baseline_source: Optional[BaselineSourceType] = None
    final_priority: PriorityLabel
    display_mode: DisplayMode
    status: StatusLabel
    confidence_factors: list[str] = []
    escalation_reason: Optional[str] = None
    deadline_info: Optional[DeadlineInfo] = None
