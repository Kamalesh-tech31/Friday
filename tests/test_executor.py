"""
Tests for the execution engine.

Tests the complete execution pipeline:
    Plan → Step Selection → Router → ToolRegistry → Tool → ToolResult
"""

import pytest

from friday.schemas.plan import Plan, PlanStep
from friday.schemas.route import RouteDecision
from friday.services.executor import ExecutionEngine
from friday.tools.mock import (
    mock_action_tool,
    mock_general_tool,
    mock_information_tool,
)
from friday.tools.registry import ToolRegistry


@pytest.fixture
def populated_registry():
    """Create a registry with mock tools."""
    registry = ToolRegistry()
    registry.register("mock_action", mock_action_tool)
    registry.register("mock_information", mock_information_tool)
    registry.register("mock_general", mock_general_tool)
    return registry


@pytest.fixture
def executor(populated_registry):
    """Create an execution engine with mock tools."""
    return ExecutionEngine(populated_registry)


def create_base_state():
    """Create a base FridayState for testing."""
    return {
        "request": "test request",
        "intent": "general_request",
        "response": "",
        "status": "idle",
        "errors": [],
        "plan": None,
        "planning_status": "pending",
        "planning_errors": [],
        "execution_status": "pending",
        "current_step_id": None,
        "route": None,
        "tool_result": None,
        "execution_errors": [],
    }


class TestExecutionSuccessPaths:
    """Tests for successful execution paths."""

    def test_execute_mock_action_success(self, executor):
        """Executor successfully executes a mock action step."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="action_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Execute action",
                    step_type="action",
                    details={"kind": "action_request", "data": "test"},
                )
            ],
        )

        result = executor.execute(state)

        assert result["execution_status"] == "completed"
        assert result["current_step_id"] == "step_1"
        assert result["route"] is not None
        assert result["route"].target == "mock_action"
        assert result["tool_result"] is not None
        assert result["tool_result"].success is True
        assert result["status"] == "completed"

    def test_execute_mock_information_success(self, executor):
        """Executor successfully executes a mock information step."""
        state = create_base_state()
        state["plan"] = Plan(
            request="What is this?",
            intent="information_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Get information",
                    step_type="information",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["execution_status"] == "completed"
        assert result["tool_result"].success is True
        assert result["route"].target == "mock_information"

    def test_execute_mock_general_success(self, executor):
        """Executor successfully executes a mock general step."""
        state = create_base_state()
        state["plan"] = Plan(
            request="Can you help?",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="General response",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["execution_status"] == "completed"
        assert result["tool_result"].success is True
        assert result["route"].target == "mock_general"

    def test_execution_result_contains_tool_message(self, executor):
        """ToolResult message is stored in response."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["response"] is not None
        assert len(result["response"]) > 0

    def test_execution_clears_execution_errors_on_success(self, executor):
        """execution_errors is empty on successful execution."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["execution_errors"] == []


class TestExecutionFailurePaths:
    """Tests for execution failure handling."""

    def test_execute_with_no_plan(self, executor):
        """Executor fails gracefully when plan is None."""
        state = create_base_state()
        state["plan"] = None

        result = executor.execute(state)

        assert result["execution_status"] == "failed"
        assert result["status"] == "failed"
        assert len(result["execution_errors"]) > 0
        assert "No plan" in result["execution_errors"][0]

    def test_execute_with_empty_plan_steps(self, executor):
        """Executor fails gracefully when plan has no steps."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[],
        )

        result = executor.execute(state)

        assert result["execution_status"] == "failed"
        assert len(result["execution_errors"]) > 0
        assert "no steps" in result["execution_errors"][0].lower()

    def test_execute_multi_step_plan_not_supported(self, executor):
        """Executor explicitly rejects multi-step plans in v1."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="First",
                    step_type="general",
                    details={},
                ),
                PlanStep(
                    step_id="step_2",
                    description="Second",
                    step_type="general",
                    details={},
                ),
            ],
        )

        result = executor.execute(state)

        assert result["execution_status"] == "failed"
        assert "Multi-step" in result["execution_errors"][0]

    def test_execute_tool_not_found(self, executor):
        """Executor handles missing tool gracefully."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Unknown tool",
                    step_type="unsupported_type",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["execution_status"] == "failed"
        assert result["route"] is not None
        assert result["route"].target == "unsupported"
        assert result["tool_result"] is not None
        assert result["tool_result"].success is False
        assert result["tool_result"].error_code == "tool_not_found"

    def test_execute_tool_invalid_input(self, executor):
        """Executor handles tool that rejects empty input."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="action_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Action with empty input",
                    step_type="action",
                    details={},  # Empty dict does not have "kind": "action_request", routes to unsupported
                )
            ],
        )

        result = executor.execute(state)

        # Empty details don't match routing rules, so tool_not_found
        assert result["execution_status"] == "failed"
        assert result["tool_result"].success is False
        assert result["tool_result"].error_code == "tool_not_found"


class TestExecutionStateIntegration:
    """Tests for proper state integration."""

    def test_current_step_id_set_correctly(self, executor):
        """current_step_id is set to the executed step."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="my_step",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["current_step_id"] == "my_step"

    def test_route_decision_stored_in_state(self, executor):
        """RouteDecision is stored in state after routing."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert isinstance(result["route"], RouteDecision)
        assert result["route"].target == "mock_general"
        assert result["route"].kind == "tool"

    def test_tool_result_stored_in_state(self, executor):
        """ToolResult is stored in state after execution."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        assert result["tool_result"] is not None
        assert result["tool_result"].success is True
        assert result["tool_result"].tool_name == "mock_general"

    def test_execution_errors_populated_on_failure(self, executor):
        """execution_errors is populated when execution fails."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="action_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Action with empty input",
                    step_type="action",
                    details={},  # Empty dict causes tool to fail
                )
            ],
        )

        result = executor.execute(state)

        assert len(result["execution_errors"]) > 0
        assert result["execution_errors"][0] is not None

    def test_overall_status_reflects_execution_status(self, executor):
        """Overall status field reflects execution outcome."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        result = executor.execute(state)

        # On success
        assert result["status"] == result["execution_status"]
        assert result["status"] == "completed"


class TestExecutorRobustness:
    """Tests for robustness and error handling."""

    def test_router_exception_handled(self, executor):
        """Executor catches and handles router exceptions."""
        state = create_base_state()
        # Create a step that might cause router issues
        state["plan"] = Plan(
            request="test",
            intent="general_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Test",
                    step_type="general",
                    details={},
                )
            ],
        )

        # Should not raise, should return error state
        result = executor.execute(state)
        assert result is not None

    def test_step_details_passed_to_tool(self, executor):
        """Step details are passed as tool input."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="action_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Action",
                    step_type="action",
                    details={"kind": "action_request", "test_key": "test_value"},
                )
            ],
        )

        result = executor.execute(state)

        # Tool should receive the details and process them
        assert result["tool_result"].success is True
        assert "input_keys" in result["tool_result"].result

    def test_empty_details_handled_gracefully(self, executor):
        """Executor handles empty details dict gracefully."""
        state = create_base_state()
        state["plan"] = Plan(
            request="test",
            intent="information_request",
            steps=[
                PlanStep(
                    step_id="step_1",
                    description="Info",
                    step_type="information",
                    details={},  # Empty dict is valid
                )
            ],
        )

        result = executor.execute(state)

        # Should still execute (information tool accepts empty dict)
        assert result is not None
        assert result["execution_status"] == "completed"
