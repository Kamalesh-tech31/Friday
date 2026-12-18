"""
Tests for the deterministic Router.
"""

import pytest

from friday.schemas.plan import PlanStep
from friday.services.router import route_step


def test_router_mock_action():
    """Router maps action step with mock kind to mock_action tool."""
    step = PlanStep(
        step_id="step_1",
        description="Mock an action",
        step_type="action",
        details={"kind": "mock"},
    )

    decision = route_step(step)

    assert decision.kind == "tool"
    assert decision.target == "mock_action"
    assert "mock action" in decision.reason.lower()


def test_router_information_request():
    """Router maps information step to mock_information tool."""
    step = PlanStep(
        step_id="step_1",
        description="Provide information",
        step_type="information",
        details={},
    )

    decision = route_step(step)

    assert decision.kind == "tool"
    assert decision.target == "mock_information"
    assert "information" in decision.reason.lower()


def test_router_general_request():
    """Router maps general step to mock_general tool."""
    step = PlanStep(
        step_id="step_1",
        description="General request",
        step_type="general",
        details={},
    )

    decision = route_step(step)

    assert decision.kind == "tool"
    assert decision.target == "mock_general"


def test_router_unsupported_step_type():
    """Router routes unsupported step_type to 'unsupported' target."""
    step = PlanStep(
        step_id="step_1",
        description="Unsupported",
        step_type="unknown_type",
        details={},
    )

    decision = route_step(step)

    assert decision.kind == "tool"
    assert decision.target == "unsupported"


def test_router_case_insensitive():
    """Router is case-insensitive for step_type."""
    step = PlanStep(
        step_id="step_1",
        description="Info",
        step_type="INFORMATION",
        details={},
    )

    decision = route_step(step)

    assert decision.target == "mock_information"


def test_router_deterministic():
    """Router is deterministic: same input produces same output."""
    step = PlanStep(
        step_id="step_1",
        description="Action",
        step_type="action",
        details={"kind": "mock"},
    )

    decision1 = route_step(step)
    decision2 = route_step(step)

    assert decision1.target == decision2.target
    assert decision1.kind == decision2.kind
