"""
Mock tools for Jarvis v1.

These are local test tools that require no external API or credentials.
They demonstrate the tool execution contract without external dependencies.
"""

from typing import Any

from jarvis.schemas.tool_result import ToolResult


def mock_action_tool(input_data: dict[str, Any]) -> ToolResult:
    """
    Mock action tool for testing the execution pipeline.

    Accepts arbitrary input and returns a successful ToolResult.
    No external APIs, no credentials required.
    """
    if not isinstance(input_data, dict):
        return ToolResult(
            success=False,
            tool_name="mock_action",
            result=None,
            error_code="invalid_input",
            message="Input must be a dictionary",
        )

    # Mock execution: succeed if any input provided
    if not input_data:
        return ToolResult(
            success=False,
            tool_name="mock_action",
            result=None,
            error_code="invalid_input",
            message="Input data cannot be empty",
        )

    return ToolResult(
        success=True,
        tool_name="mock_action",
        result={
            "status": "executed",
            "input_keys": list(input_data.keys()),
            "message": "Mock action completed successfully",
        },
        message="Mock action executed without error",
    )


def mock_information_tool(input_data: dict[str, Any]) -> ToolResult:
    """
    Mock information tool for testing information requests.

    Returns mock informational response.
    No external APIs, no credentials required.
    """
    if not isinstance(input_data, dict):
        return ToolResult(
            success=False,
            tool_name="mock_information",
            result=None,
            error_code="invalid_input",
            message="Input must be a dictionary",
        )

    return ToolResult(
        success=True,
        tool_name="mock_information",
        result={
            "information": "This is mock information provided by the information tool.",
            "source": "mock",
        },
        message="Information retrieved successfully",
    )


def mock_general_tool(input_data: dict[str, Any]) -> ToolResult:
    """
    Mock general tool for testing general requests.

    Returns a generic response.
    No external APIs, no credentials required.
    """
    if not isinstance(input_data, dict):
        return ToolResult(
            success=False,
            tool_name="mock_general",
            result=None,
            error_code="invalid_input",
            message="Input must be a dictionary",
        )

    return ToolResult(
        success=True,
        tool_name="mock_general",
        result={
            "response": "General request processed",
            "status": "ready",
        },
        message="General request handled",
    )
