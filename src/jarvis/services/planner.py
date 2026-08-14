from jarvis.schemas.intent import IntentLabel
from jarvis.schemas.plan import Plan, PlanStep


def plan_request(request: str, intent: IntentLabel) -> Plan:
    """
    Create a deterministic, transparent plan for a classified request.

    This v1 planner is intentionally simple: it creates a single-step plan for
    each supported intent category without tool execution mapping.
    """
    if not request or not request.strip():
        raise ValueError("Request cannot be empty")

    normalized_request = request.strip()

    if intent == "information_request":
        steps = [
            PlanStep(
                step_id="step_1",
                description="Provide the requested information clearly and directly.",
                step_type="information",
                details={"kind": "informational_response"},
                depends_on=[],
            )
        ]
    elif intent == "action_request":
        steps = [
            PlanStep(
                step_id="step_1",
                description="Prepare and execute the requested action intent.",
                step_type="action",
                details={"kind": "action_request"},
                depends_on=[],
            )
        ]
    elif intent == "general_request":
        steps = [
            PlanStep(
                step_id="step_1",
                description="Address the request with a general response or next-step guidance.",
                step_type="general",
                details={"kind": "general_request"},
                depends_on=[],
            )
        ]
    else:
        raise ValueError(f"Unsupported intent: {intent}")

    return Plan(
        request=normalized_request,
        intent=intent,
        steps=steps,
    )
