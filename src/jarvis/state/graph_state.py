from typing import Literal, TypedDict

from jarvis.schemas.intent import IntentLabel
from jarvis.schemas.plan import Plan


class JarvisState(TypedDict):
    request: str
    intent: IntentLabel
    response: str
    status: Literal["idle", "processing", "completed", "failed"]
    errors: list[str]
    plan: Plan | None
    planning_status: Literal["pending", "generated", "failed"]
    planning_errors: list[str]