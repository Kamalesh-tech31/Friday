import pytest

from friday.schemas.plan import Plan, PlanStep, StepKind, StepType
from friday.services.planner import plan_request
from friday.services.router import route_step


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


@pytest.mark.parametrize(
    ("request_text", "intent", "expected_step_type", "expected_kind", "expected_target"),
    [
        ("What is recursion?", "information_request", StepType.INFORMATION, StepKind.INFORMATIONAL_RESPONSE, "mock_information"),
        ("Read my emails", "action_request", StepType.INFORMATION, StepKind.EMAIL_READ, "read_emails"),
        ("Send an email to John", "action_request", StepType.ACTION, StepKind.ACTION_REQUEST, "mock_action"),
        ("Can you help me with something?", "general_request", StepType.GENERAL, StepKind.GENERAL_REQUEST, "mock_general"),
    ],
)
def test_planner_to_router_round_trip(
    request_text, intent, expected_step_type, expected_kind, expected_target
):
    plan = plan_request(request_text, intent)
    step = plan.steps[0]

    assert step.step_type == expected_step_type
    assert step.details["kind"] == expected_kind

    decision = route_step(step)
    assert decision.kind == "tool"
    assert decision.target == expected_target
