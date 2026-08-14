"""
Tests for mock tools.
"""

import pytest

from jarvis.tools.mock import (
    mock_action_tool,
    mock_general_tool,
    mock_information_tool,
)


class TestMockActionTool:
    """Test suite for mock_action_tool."""

    def test_mock_action_success(self):
        """mock_action_tool returns successful result with valid input."""
        result = mock_action_tool({"request": "test"})

        assert result.success is True
        assert result.tool_name == "mock_action"
        assert result.result is not None
        assert result.error_code is None
        assert result.message is not None

    def test_mock_action_empty_input(self):
        """mock_action_tool fails with empty input dict."""
        result = mock_action_tool({})

        assert result.success is False
        assert result.tool_name == "mock_action"
        assert result.error_code == "invalid_input"
        assert result.result is None

    def test_mock_action_invalid_input_type(self):
        """mock_action_tool fails if input is not a dict."""
        result = mock_action_tool("not a dict")

        assert result.success is False
        assert result.error_code == "invalid_input"

    def test_mock_action_includes_input_keys(self):
        """mock_action_tool result includes the input keys."""
        result = mock_action_tool({"key1": "value1", "key2": "value2"})

        assert result.success is True
        assert "input_keys" in result.result
        assert set(result.result["input_keys"]) == {"key1", "key2"}


class TestMockInformationTool:
    """Test suite for mock_information_tool."""

    def test_mock_information_success(self):
        """mock_information_tool returns successful result."""
        result = mock_information_tool({})

        assert result.success is True
        assert result.tool_name == "mock_information"
        assert result.result is not None
        assert "information" in result.result
        assert result.message is not None

    def test_mock_information_invalid_input_type(self):
        """mock_information_tool fails if input is not a dict."""
        result = mock_information_tool("not a dict")

        assert result.success is False
        assert result.error_code == "invalid_input"

    def test_mock_information_empty_input_succeeds(self):
        """mock_information_tool succeeds even with empty input."""
        result = mock_information_tool({})

        assert result.success is True


class TestMockGeneralTool:
    """Test suite for mock_general_tool."""

    def test_mock_general_success(self):
        """mock_general_tool returns successful result."""
        result = mock_general_tool({})

        assert result.success is True
        assert result.tool_name == "mock_general"
        assert result.result is not None
        assert "response" in result.result
        assert result.message is not None

    def test_mock_general_invalid_input_type(self):
        """mock_general_tool fails if input is not a dict."""
        result = mock_general_tool("not a dict")

        assert result.success is False
        assert result.error_code == "invalid_input"

    def test_mock_general_empty_input_succeeds(self):
        """mock_general_tool succeeds even with empty input."""
        result = mock_general_tool({})

        assert result.success is True
