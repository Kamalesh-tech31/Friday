"""
Execution node for the Friday LangGraph workflow.

Handles tool execution as a distinct workflow stage.
"""

from friday.services.executor import ExecutionEngine
from friday.state.graph_state import FridayState
from friday.tools.registry import ToolRegistry


def create_execution_node(registry: ToolRegistry):
    """
    Create an execution node for LangGraph.

    Args:
        registry: ToolRegistry for tool resolution

    Returns:
        A node function that can be added to the LangGraph
    """

    engine = ExecutionEngine(registry)

    def execution_node(state: FridayState) -> FridayState:
        """
        Execute the plan using the ExecutionEngine.

        This node only runs if the plan was successfully generated.
        """
        # Skip execution if planning failed
        if state.get("planning_status") == "failed":
            return {
                **state,
                "execution_status": "pending",
                "current_step_id": None,
                "route": None,
                "tool_result": None,
                "execution_errors": [],
            }

        # Execute the plan
        return engine.execute(state)

    return execution_node
