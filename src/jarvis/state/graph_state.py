from typing import Literal, TypedDict

from jarvis.schemas.intent import IntentLabel
from jarvis.schemas.plan import Plan
from jarvis.schemas.route import RouteDecision
from jarvis.schemas.tool_result import ToolResult


class JarvisState(TypedDict):
    request: str
    intent: IntentLabel
    response: str
    status: Literal["idle", "processing", "completed", "failed"]
    errors: list[str]
    plan: Plan | None
    planning_status: Literal["pending", "generated", "failed"]
    planning_errors: list[str]
    execution_status: Literal["pending", "running", "completed", "failed"]
    current_step_id: str | None
    route: RouteDecision | None
    tool_result: ToolResult | None
    execution_errors: list[str]