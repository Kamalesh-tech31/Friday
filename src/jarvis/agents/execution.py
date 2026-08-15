"""
Execution node for the Jarvis LangGraph workflow.

Handles tool execution as a distinct workflow stage.
"""

from jarvis.services.executor import ExecutionEngine
from jarvis.state.graph_state import JarvisState
from jarvis.tools.registry import ToolRegistry


def create_execution_node(registry: ToolRegistry):
    """
    Create an execution node for LangGraph.

    Args:
        registry: ToolRegistry for tool resolution

    Returns:
        A node function that can be added to the LangGraph
    """

    engine = ExecutionEngine(registry)

    def execution_node(state: JarvisState) -> JarvisState:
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
