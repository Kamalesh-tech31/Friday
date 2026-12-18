import pytest

from friday.schemas.plan import Plan, PlanStep
from friday.services.planner import plan_request


def test_plan_request_information_request():
    plan = plan_request("What is recursion?", "information_request")

    assert isinstance(plan, Plan)
    assert plan.request == "What is recursion?"
    assert plan.intent == "information_request"
    assert len(plan.steps) == 1
    assert plan.steps[0] == PlanStep(
        step_id="step_1",
        description="Provide the requested information clearly and directly.",
        step_type="information",
        details={"kind": "informational_response"},
        depends_on=[],
    )


def test_plan_request_action_request():
    plan = plan_request("Send an email to John", "action_request")

    assert isinstance(plan, Plan)
    assert plan.request == "Send an email to John"
    assert plan.intent == "action_request"
    assert len(plan.steps) == 1
    assert plan.steps[0].step_type == "action"
    assert plan.steps[0].depends_on == []


def test_plan_request_general_request():
    plan = plan_request("Can you help me with something?", "general_request")

    assert isinstance(plan, Plan)
    assert plan.request == "Can you help me with something?"
    assert plan.intent == "general_request"
    assert len(plan.steps) == 1
    assert plan.steps[0].step_type == "general"


def test_plan_request_invalid_empty_request():
    with pytest.raises(ValueError, match="Request cannot be empty"):
        plan_request("   ", "general_request")
