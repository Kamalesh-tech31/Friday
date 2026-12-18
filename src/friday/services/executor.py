"""
Execution service for Friday.

Orchestrates the execution pipeline:
    Plan → Step Selection → Router → ToolRegistry → Tool → ToolResult
"""

from typing import Any

from friday.schemas.plan import Plan
from friday.schemas.tool_result import ToolResult
from friday.services.router import route_step
from friday.state.graph_state import FridayState
from friday.tools.registry import ToolRegistry


class ExecutionEngine:
    """
    Minimal execution engine for Friday v1.

    Responsibilities:
    1. Select the next executable PlanStep
    2. Route the step to a capability
    3. Resolve the tool from registry
    4. Execute the tool
    5. Return updated state

    Does NOT:
    - classify intent
    - create plans
    - contain routing rules
    - contain tool business logic
    - contain OAuth or credentials
    """

    def __init__(self, registry: ToolRegistry):
        """
        Initialize the execution engine with a tool registry.

        Args:
            registry: ToolRegistry for tool resolution
        """
        self.registry = registry

    def execute(self, state: FridayState) -> FridayState:
        """
        Execute the next step from the plan.

        For v1, executes only the first step.
        Multi-step execution is explicitly not supported.

        Args:
            state: Current FridayState

        Returns:
            Updated FridayState with execution results
        """

        # Check if we have a plan
        plan: Plan | None = state.get("plan")

        if plan is None:
            return self._error_response(
                state,
                "No plan to execute",
            )

        if not plan.steps:
            return self._error_response(
                state,
                "Plan contains no steps",
            )

        # v1: Single-step execution only
        if len(plan.steps) > 1:
            return self._error_response(
                state,
                "Multi-step execution not yet supported (v1 limitation)",
            )

        step = plan.steps[0]

        # Route the step
        try:
            route = route_step(step)
        except Exception as exc:
            return self._error_response(
                state,
                f"Router error: {exc}",
            )

        # Retrieve the tool from registry
        tool = self.registry.get_tool(route.target)

        if tool is None:
            return self._tool_not_found_response(
                state,
                step.step_id,
                route,
                route.target,
            )

        # Prepare tool input from step details
        tool_input = step.details or {}

        # Execute the tool
        try:
            tool_result = tool(tool_input)
        except Exception as exc:
            return self._unexpected_error_response(
                state,
                step.step_id,
                route,
                f"Unexpected error during tool execution: {exc}",
            )

        # Verify tool returned ToolResult
        if not isinstance(tool_result, ToolResult):
            return self._unexpected_error_response(
                state,
                step.step_id,
                route,
                f"Tool did not return ToolResult: {type(tool_result)}",
            )

        # Success: update state with execution results
        return {
            **state,
            "execution_status": "completed" if tool_result.success else "failed",
            "current_step_id": step.step_id,
            "route": route,
            "tool_result": tool_result,
            "execution_errors": []
            if tool_result.success
            else [tool_result.message or "Tool execution failed"],
            "status": "completed" if tool_result.success else "failed",
            "response": tool_result.message or "",
            "errors": []
            if tool_result.success
            else [tool_result.message or "Execution failed"],
        }

    def _error_response(self, state: FridayState, error_message: str) -> FridayState:
        """Return an error response state."""
        return {
            **state,
            "execution_status": "failed",
            "current_step_id": None,
            "route": None,
            "tool_result": None,
            "execution_errors": [error_message],
            "status": "failed",
            "errors": [*state.get("errors", []), error_message],
        }

    def _tool_not_found_response(
        self,
        state: FridayState,
        step_id: str,
        route,
        tool_name: str,
    ) -> FridayState:
        """Return a tool-not-found failure response."""
        error_message = f"Tool not found in registry: {tool_name}"
        return {
            **state,
            "execution_status": "failed",
            "current_step_id": step_id,
            "route": route,
            "tool_result": ToolResult(
                success=False,
                tool_name=tool_name,
                error_code="tool_not_found",
                message=error_message,
            ),
            "execution_errors": [error_message],
            "status": "failed",
            "errors": [*state.get("errors", []), error_message],
        }

    def _unexpected_error_response(
        self,
        state: FridayState,
        step_id: str,
        route,
        error_message: str,
    ) -> FridayState:
        """Return an unexpected error response."""
        return {
            **state,
            "execution_status": "failed",
            "current_step_id": step_id,
            "route": route,
            "tool_result": None,
            "execution_errors": [error_message],
            "status": "failed",
            "errors": [*state.get("errors", []), error_message],
        }
