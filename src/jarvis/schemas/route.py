from typing import Literal

from pydantic import BaseModel, Field


class RouteDecision(BaseModel):
    """
    Structured decision of which capability should handle a plan step.

    The Router maps a PlanStep to a RouteDecision.
    The RouteDecision specifies the selected capability without executing it.
    """

    kind: Literal["tool", "agent"] = Field(
        default="tool",
        description="Whether the decision routes to a tool or specialized agent.",
    )
    target: str = Field(
        ...,
        min_length=1,
        description="Capability identifier: tool name or agent type.",
    )
    reason: str = Field(
        ...,
        min_length=1,
        description="Explanation of why this capability was selected.",
    )
