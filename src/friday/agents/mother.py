from friday.schemas.plan import Plan
from friday.services.intent_classifier import classify_intent
from friday.services.planner import plan_request
from friday.state.graph_state import FridayState


def mother_node(state: FridayState) -> FridayState:
    """
    Minimal Mother Agent node for the current workflow phase.

    The node validates the request, classifies it, creates a plan, and updates
    the state contract for planning v1.
    """

    request = state.get("request", "")

    if not request.strip():
        return {
            **state,
            "response": "",
            "status": "failed",
            "errors": ["Request is empty."],
            "plan": None,
            "planning_status": "failed",
            "planning_errors": ["Request is empty."],
        }

    intent = classify_intent(request)

    try:
        plan: Plan = plan_request(request, intent)
    except ValueError as exc:
        return {
            **state,
            "intent": intent,
            "response": "",
            "status": "failed",
            "errors": [str(exc)],
            "plan": None,
            "planning_status": "failed",
            "planning_errors": [str(exc)],
        }

    return {
        **state,
        "intent": intent,
        "plan": plan,
        "planning_status": "generated",
        "planning_errors": [],
        "response": f"Mother received: {request}",
        "status": "completed",
        "errors": [],
    }