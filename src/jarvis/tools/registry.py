"""
Minimal tool registry for Jarvis.

Maps tool identifiers to tool implementations.
Provides no plugin loading, dependency injection, or marketplace features.
"""

from typing import Any, Callable

from jarvis.schemas.tool_result import ToolResult


class ToolRegistry:
    """
    Simple registry mapping tool names to tool implementations.

    A Tool is any callable that accepts a dict and returns a ToolResult.
    """

    def __init__(self):
        self._tools: dict[str, Callable[[dict[str, Any]], ToolResult]] = {}

    def register(self, name: str, tool: Callable[[dict[str, Any]], ToolResult]) -> None:
        """
        Register a tool by name.

        Args:
            name: unique tool identifier
            tool: callable(input_dict) -> ToolResult
        """
        if not name or not name.strip():
            raise ValueError("Tool name cannot be empty")
        if not callable(tool):
            raise TypeError("Tool must be callable")
        self._tools[name] = tool

    def get_tool(self, name: str) -> Callable[[dict[str, Any]], ToolResult] | None:
        """
        Retrieve a registered tool by name.

        Returns:
            Tool callable, or None if not registered.
        """
        return self._tools.get(name)

    def list_tools(self) -> list[str]:
        """
        Return a list of all registered tool names.
        """
        return list(self._tools.keys())

    def has_tool(self, name: str) -> bool:
        """
        Check whether a tool is registered.
        """
        return name in self._tools
