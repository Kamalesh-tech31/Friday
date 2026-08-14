"""
Tests for ToolRegistry.
"""

import pytest

from jarvis.schemas.tool_result import ToolResult
from jarvis.tools.registry import ToolRegistry


def simple_tool(input_data: dict) -> ToolResult:
    """A simple test tool."""
    return ToolResult(
        success=True,
        tool_name="simple_tool",
        result={"status": "ok"},
    )


def failing_tool(input_data: dict) -> ToolResult:
    """A tool that fails."""
    return ToolResult(
        success=False,
        tool_name="failing_tool",
        error_code="test_failure",
        message="This tool always fails",
    )


def test_tool_registry_register_and_get():
    """Tool can be registered and retrieved."""
    registry = ToolRegistry()
    registry.register("simple", simple_tool)

    retrieved = registry.get_tool("simple")
    assert retrieved is simple_tool


def test_tool_registry_get_missing_tool():
    """Retrieving a missing tool returns None."""
    registry = ToolRegistry()

    retrieved = registry.get_tool("nonexistent")
    assert retrieved is None


def test_tool_registry_has_tool():
    """has_tool returns True for registered tools."""
    registry = ToolRegistry()
    registry.register("simple", simple_tool)

    assert registry.has_tool("simple") is True
    assert registry.has_tool("nonexistent") is False


def test_tool_registry_list_tools():
    """list_tools returns all registered tool names."""
    registry = ToolRegistry()
    registry.register("tool1", simple_tool)
    registry.register("tool2", failing_tool)

    tools = registry.list_tools()
    assert "tool1" in tools
    assert "tool2" in tools
    assert len(tools) == 2


def test_tool_registry_empty_list():
    """list_tools returns empty list for empty registry."""
    registry = ToolRegistry()

    tools = registry.list_tools()
    assert tools == []


def test_tool_registry_empty_name_fails():
    """Registering with empty name fails."""
    registry = ToolRegistry()

    with pytest.raises(ValueError):
        registry.register("", simple_tool)


def test_tool_registry_whitespace_name_fails():
    """Registering with whitespace-only name fails."""
    registry = ToolRegistry()

    with pytest.raises(ValueError):
        registry.register("   ", simple_tool)


def test_tool_registry_non_callable_fails():
    """Registering a non-callable fails."""
    registry = ToolRegistry()

    with pytest.raises(TypeError):
        registry.register("not_tool", "not a callable")


def test_tool_registry_register_multiple():
    """Multiple tools can be registered and retrieved independently."""
    registry = ToolRegistry()
    registry.register("tool1", simple_tool)
    registry.register("tool2", failing_tool)

    tool1 = registry.get_tool("tool1")
    tool2 = registry.get_tool("tool2")

    assert tool1 is simple_tool
    assert tool2 is failing_tool


def test_tool_registry_overwrite_tool():
    """Registering with the same name overwrites."""
    registry = ToolRegistry()
    registry.register("tool", simple_tool)
    registry.register("tool", failing_tool)

    retrieved = registry.get_tool("tool")
    assert retrieved is failing_tool
