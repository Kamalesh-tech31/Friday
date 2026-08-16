from unittest.mock import MagicMock, patch

from jarvis.config.settings import Settings
from jarvis.schemas.plan import Plan
from jarvis.schemas.tool_result import ToolResult
from jarvis.workflows.mother_workflow import build_mother_graph


def test_mother_workflow():
    graph = build_mother_graph()

    initial_state = {
        "request": "Prepare my work for tomorrow.",
        "intent": "",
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

    result = graph.invoke(initial_state)

    assert result["request"] == "Prepare my work for tomorrow."
    assert result["intent"] == "general_request"
    assert isinstance(result["plan"], Plan)
    assert result["plan"].intent == "general_request"
    assert result["planning_status"] == "generated"
    assert result["planning_errors"] == []
    # Response now comes from tool execution, not Mother
    assert result["response"] is not None
    assert len(result["response"]) > 0
    assert result["status"] == "completed"
    assert result["errors"] == []
    # Verify execution completed successfully with tool execution
    assert result["execution_status"] == "completed"
    assert result["current_step_id"] == "step_1"
    assert result["route"] is not None
    assert result["route"].target == "mock_general"
    assert result["tool_result"] is not None
    assert result["tool_result"].success is True
    assert result["tool_result"].tool_name == "mock_general"


def test_build_mother_graph_falls_back_when_gmail_is_disabled():
    settings = Settings(gmail_enabled=False)

    with patch("jarvis.workflows.mother_workflow.get_settings", return_value=settings):
        graph = build_mother_graph()

        result = graph.invoke({
            "request": "Show me my emails.",
            "intent": "",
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
        })

    assert result["route"] is not None
    assert result["route"].target == "read_emails"
    assert result["tool_result"] is not None
    assert result["tool_result"].tool_name == "read_emails"
    assert result["tool_result"].success is False
    assert result["tool_result"].error_code == "gmail_not_configured"
    assert "Gmail is not configured" in result["tool_result"].message
    assert "tool_not_found" not in str(result["tool_result"].error_code)


def test_build_mother_graph_falls_back_when_gmail_service_init_fails():
    settings = Settings(
        gmail_enabled=True,
        gmail_oauth_client_config="~/.jarvis/client_secret.json",
        gmail_credentials_path="~/.jarvis/creds.json",
    )

    with patch("jarvis.workflows.mother_workflow.get_settings", return_value=settings), \
         patch("jarvis.workflows.mother_workflow.GmailService", side_effect=FileNotFoundError("client_secret=hidden-secret token=abc123 refresh token=xyz Authorization: Bearer AAA")):
        graph = build_mother_graph()

        result = graph.invoke({
            "request": "Show me my emails.",
            "intent": "",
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
        })

    assert result["route"] is not None
    assert result["route"].target == "read_emails"
    assert result["tool_result"] is not None
    assert result["tool_result"].error_code == "gmail_not_configured"
    assert "Gmail is not configured" in result["tool_result"].message
    assert "secret" not in result["tool_result"].message.lower()
    assert "token" not in result["tool_result"].message.lower()
    assert "authorization" not in result["tool_result"].message.lower()


def test_build_mother_graph_keeps_general_tools_unaffected():
    settings = Settings(gmail_enabled=False)

    with patch("jarvis.workflows.mother_workflow.get_settings", return_value=settings):
        graph = build_mother_graph()

        result = graph.invoke({
            "request": "Prepare my work for tomorrow.",
            "intent": "",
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
        })

    assert result["route"] is not None
    assert result["route"].target == "mock_general"
    assert result["tool_result"] is not None
    assert result["tool_result"].tool_name == "mock_general"
    assert result["tool_result"].success is True


def test_mother_workflow_empty_request():
    graph = build_mother_graph()

    initial_state = {
        "request": "",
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

    result = graph.invoke(initial_state)

    assert result["request"] == ""
    assert result["intent"] == "general_request"
    assert result["plan"] is None
    assert result["planning_status"] == "failed"
    assert result["planning_errors"] == ["Request is empty."]
    assert result["response"] == ""
    assert result["status"] == "failed"
    assert result["errors"] == ["Request is empty."]
    # Execution should not have run due to planning failure
    assert result["execution_status"] == "pending"
    assert result["tool_result"] is None