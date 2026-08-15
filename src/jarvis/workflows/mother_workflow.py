from langgraph.graph import END, START, StateGraph

from jarvis.agents.execution import create_execution_node
from jarvis.agents.mother import mother_node
from jarvis.config.settings import get_settings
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

    # Bootstrap: Create Gmail services only if enabled
    if settings.gmail_enabled:
        try:
            gmail_service = GmailService(settings)
            priority_service = EmailPriorityService()
            read_emails_tool = ReadEmailsTool(
                gmail_service=gmail_service,
                priority_service=priority_service,
            )

            # Register Gmail read emails tool
            registry.register("read_emails", read_emails_tool)
        except (ValueError, FileNotFoundError) as e:
            # Gmail service initialization failed
            # This is expected if Gmail credentials/config not set up yet
            pass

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