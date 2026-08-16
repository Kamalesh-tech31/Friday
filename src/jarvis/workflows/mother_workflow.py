from typing import Any

from langgraph.graph import END, START, StateGraph

from jarvis.agents.execution import create_execution_node
from jarvis.agents.mother import mother_node
from jarvis.config.settings import get_settings
from jarvis.schemas.tool_result import ToolResult
from jarvis.services.email_priority import EmailPriorityService
from jarvis.services.provider.gmail_service import GmailService
from jarvis.state.graph_state import JarvisState
from jarvis.tools.mock import (
    mock_action_tool,
    mock_general_tool,
    mock_information_tool,
)
from jarvis.tools.read_emails import ReadEmailsTool
from jarvis.tools.registry import ToolRegistry


def _read_emails_not_configured_tool(input_data: dict[str, Any]) -> ToolResult:
    """Safe fallback for valid email-reading requests when Gmail is unavailable."""
    if not isinstance(input_data, dict):
        return ToolResult(
            success=False,
            tool_name="read_emails",
            result=None,
            error_code="gmail_not_configured",
            message="Gmail is not configured. Please configure Gmail integration to read emails.",
        )

    return ToolResult(
        success=False,
        tool_name="read_emails",
        result=None,
        error_code="gmail_not_configured",
        message="Gmail is not configured. Please configure Gmail integration to read emails.",
    )


def build_mother_graph():
    """
    Build the Jarvis orchestration graph.

    Flow:
        START
          ↓
        Mother (intent + planning)
          ↓
        Execution (tool execution)
          ↓
        END

    Bootstrap creates services and registers tools.
    Gmail service is optional and only created if gmail_enabled=True.
    """

    # Bootstrap: Initialize configuration
    settings = get_settings()

    # Initialize tool registry with mock tools
    registry = ToolRegistry()
    registry.register("mock_action", mock_action_tool)
    registry.register("mock_information", mock_information_tool)
    registry.register("mock_general", mock_general_tool)

    # Register the real Gmail-backed tool when configured, otherwise install a safe
    # fallback so the valid email-reading route never collapses into tool_not_found.
    if settings.gmail_enabled:
        try:
            gmail_service = GmailService(settings)
            priority_service = EmailPriorityService()
            read_emails_tool = ReadEmailsTool(
                gmail_service=gmail_service,
                priority_service=priority_service,
            )
            registry.register("read_emails", read_emails_tool)
        except Exception:
            registry.register("read_emails", _read_emails_not_configured_tool)
    else:
        registry.register("read_emails", _read_emails_not_configured_tool)

    # Build the graph
    graph = StateGraph(JarvisState)

    # Add nodes
    graph.add_node("mother", mother_node)
    graph.add_node("execution", create_execution_node(registry))

    # Add edges
    graph.add_edge(START, "mother")
    graph.add_edge("mother", "execution")
    graph.add_edge("execution", END)

    return graph.compile()