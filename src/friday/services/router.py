"""
Deterministic router for Friday.

Maps PlanStep to RouteDecision.
Chooses which capability/tool should handle the step.
"""

from friday.schemas.plan import PlanStep, StepKind, StepType
from friday.schemas.route import RouteDecision


def route_step(step: PlanStep) -> RouteDecision:
    """
    Determine which capability should handle a plan step.

    Uses deterministic rule-based routing.
    Does not use LLM, embeddings, or confidence scores.

    Args:
        step: a PlanStep from the Plan

    Returns:
        RouteDecision specifying the selected capability
    """

    step_type = step.step_type.lower()
    details = step.details or {}
    kind = details.get("kind", "").lower()

    # Rule-based routing for v1
    if step_type == StepType.ACTION and kind == StepKind.ACTION_REQUEST:
        return RouteDecision(
            kind="tool",
            target="mock_action",
            reason="matched mock action capability",
        )

    if step_type == StepType.INFORMATION:
        # Email reading capability
        if kind == StepKind.EMAIL_READ:
            return RouteDecision(
                kind="tool",
                target="read_emails",
                reason="matched email reading capability",
            )

        # Default information tool
        return RouteDecision(
            kind="tool",
            target="mock_information",
            reason="information request routed to mock information tool",
        )

    if step_type == StepType.GENERAL:
        return RouteDecision(
            kind="tool",
            target="mock_general",
            reason="general request routed to mock general tool",
        )

    # Fallback: unsupported step type
    return RouteDecision(
        kind="tool",
        target="unsupported",
        reason=f"no routing rule matches step_type={step_type}, kind={kind}",
    )
