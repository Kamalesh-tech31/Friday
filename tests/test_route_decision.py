"""
Tests for RouteDecision schema.
"""

import pytest

from friday.schemas.route import RouteDecision


def test_route_decision_creation():
    """RouteDecision can be created with required fields."""
    decision = RouteDecision(
        kind="tool",
        target="mock_action",
        reason="matched mock action capability",
    )

    assert decision.kind == "tool"
    assert decision.target == "mock_action"
    assert decision.reason == "matched mock action capability"


def test_route_decision_defaults_to_tool():
    """kind defaults to 'tool'."""
    decision = RouteDecision(
        target="some_tool",
        reason="some reason",
    )

    assert decision.kind == "tool"


def test_route_decision_agent_kind():
    """kind can be set to 'agent'."""
    decision = RouteDecision(
        kind="agent",
        target="specialized_agent",
        reason="task too complex for tool",
    )

    assert decision.kind == "agent"


def test_route_decision_empty_target_fails():
    """target cannot be empty."""
    with pytest.raises(ValueError):
        RouteDecision(
            kind="tool",
            target="",
            reason="some reason",
        )


def test_route_decision_empty_reason_fails():
    """reason cannot be empty."""
    with pytest.raises(ValueError):
        RouteDecision(
            kind="tool",
            target="mock_action",
            reason="",
        )
