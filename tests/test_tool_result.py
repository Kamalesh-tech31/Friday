"""
Tests for ToolResult schema.
"""

import pytest

from jarvis.schemas.tool_result import ToolResult


def test_tool_result_success():
    """ToolResult can represent successful execution."""
    result = ToolResult(
        success=True,
        tool_name="mock_action",
        result={"status": "done"},
        message="Action completed",
    )

    assert result.success is True
    assert result.tool_name == "mock_action"
    assert result.result == {"status": "done"}
    assert result.error_code is None
    assert result.message == "Action completed"


def test_tool_result_failure():
    """ToolResult can represent expected operational failure."""
    result = ToolResult(
        success=False,
        tool_name="mock_action",
        error_code="invalid_input",
        message="Input was invalid",
    )

    assert result.success is False
    assert result.tool_name == "mock_action"
    assert result.result is None
    assert result.error_code == "invalid_input"
    assert result.message == "Input was invalid"


def test_tool_result_tool_not_found():
    """ToolResult can represent tool not found failure."""
    result = ToolResult(
        success=False,
        tool_name="nonexistent_tool",
        error_code="tool_not_found",
        message="Tool not registered",
    )

    assert result.success is False
    assert result.error_code == "tool_not_found"


def test_tool_result_authentication_failure():
    """ToolResult can represent authentication failure."""
    result = ToolResult(
        success=False,
        tool_name="gmail_send",
        error_code="authentication_failed",
        message="OAuth token invalid",
    )

    assert result.error_code == "authentication_failed"


def test_tool_result_external_api_failure():
    """ToolResult can represent external API failure."""
    result = ToolResult(
        success=False,
        tool_name="gmail_send",
        error_code="external_api_failure",
        message="Google API returned 500",
    )

    assert result.error_code == "external_api_failure"


def test_tool_result_timeout():
    """ToolResult can represent timeout."""
    result = ToolResult(
        success=False,
        tool_name="gmail_send",
        error_code="timeout",
        message="Request took too long",
    )

    assert result.error_code == "timeout"


def test_tool_result_no_secrets():
    """ToolResult should not contain secrets or credentials.

    This is a design principle test. The schema doesn't enforce this,
    but it's important to document that tools must not return API keys,
    OAuth tokens, or other secrets in ToolResult.
    """
    result = ToolResult(
        success=True,
        tool_name="oauth_test",
        result={"user_id": "123"},
        message="Operation completed",
    )

    # Verify result contains business output, not credentials
    assert "user_id" in result.result
    assert result.message is not None
    # ToolResult should be safe to log/store/transmit without exposing secrets


def test_tool_result_empty_tool_name_fails():
    """tool_name cannot be empty."""
    with pytest.raises(ValueError):
        ToolResult(
            success=True,
            tool_name="",
            message="test",
        )
