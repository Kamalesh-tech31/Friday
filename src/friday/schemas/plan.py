from typing import Any

from pydantic import BaseModel, Field

from friday.schemas.intent import IntentLabel


class PlanStep(BaseModel):
    step_id: str = Field(..., min_length=1)
    description: str = Field(..., min_length=1)
    step_type: str = Field(..., min_length=1)
    details: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    request: str = Field(..., min_length=1)
    intent: IntentLabel
    steps: list[PlanStep] = Field(default_factory=list)
