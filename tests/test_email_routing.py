"""
Tests for email reading routing.
"""

import pytest

from friday.schemas.plan import PlanStep
from friday.schemas.route import RouteDecision
from friday.services.router import route_step


class TestEmailReadRouting:
    """Test routing of email reading capability."""

    def test_email_read_capability_routes_to_read_emails_tool(self):
        """step_type=information + kind=email_read routes to read_emails tool."""
        step = PlanStep(
            step_id="step_1",
            description="Read emails",
            step_type="information",
            details={"kind": "email_read"},
        )

        decision = route_step(step)

        assert decision.kind == "tool"
        assert decision.target == "read_emails"
        assert "email" in decision.reason.lower()

    def test_information_without_kind_routes_to_mock_information(self):
        """step_type=information without kind routes to mock information tool."""
        step = PlanStep(
            step_id="step_1",
            description="Get information",
            step_type="information",
            details={},
        )

        decision = route_step(step)

        assert decision.kind == "tool"
        assert decision.target == "mock_information"

    def test_information_with_different_kind_routes_to_mock_information(self):
        """step_type=information with non-email kind routes to mock information."""
        step = PlanStep(
            step_id="step_1",
            description="Get info",
            step_type="information",
            details={"kind": "weather"},
        )

        decision = route_step(step)

        assert decision.target == "mock_information"

    def test_email_read_case_insensitive(self):
        """step_type and kind matching is case-insensitive."""
        step = PlanStep(
            step_id="step_1",
            description="Read emails",
            step_type="INFORMATION",
            details={"kind": "EMAIL_READ"},
        )

        decision = route_step(step)

        assert decision.target == "read_emails"

    def test_action_with_email_kind_not_confused(self):
        """step_type=action with kind=email_read doesn't route to read_emails."""
        step = PlanStep(
            step_id="step_1",
            description="Send email",
            step_type="action",
            details={"kind": "email_read"},
        )

        decision = route_step(step)

        # Action steps should not route to read_emails
        # (send_email would be a different kind)
        assert decision.target != "read_emails"

    def test_existing_routing_still_works(self):
        """Existing routing rules continue to work."""
        # Action request
        step_mock_action = PlanStep(
            step_id="step_1",
            description="Action request",
            step_type="action",
            details={"kind": "action_request"},
        )

        decision = route_step(step_mock_action)
        assert decision.target == "mock_action"

        # General
        step_general = PlanStep(
            step_id="step_2",
            description="General request",
            step_type="general",
            details={},
        )

        decision = route_step(step_general)
        assert decision.target == "mock_general"

    def test_routing_decision_has_reason(self):
        """RouteDecision includes a reason."""
        step = PlanStep(
            step_id="step_1",
            description="Read emails",
            step_type="information",
            details={"kind": "email_read"},
        )

        decision = route_step(step)

        assert decision.reason is not None
        assert len(decision.reason) > 0
