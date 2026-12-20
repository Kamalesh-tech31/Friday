from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from friday.schemas.intent import IntentLabel


class StepType(StrEnum):
    INFORMATION = "information"
    ACTION = "action"
    GENERAL = "general"


class StepKind(StrEnum):
    EMAIL_READ = "email_read"
    INFORMATIONAL_RESPONSE = "informational_response"
    ACTION_REQUEST = "action_request"
    GENERAL_REQUEST = "general_request"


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
