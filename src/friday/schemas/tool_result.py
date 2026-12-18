from typing import Any

from pydantic import BaseModel, Field


class ToolResult(BaseModel):
    """
    Normalized output from tool execution.

    Represents both success and expected operational failures.
    Tools must return ToolResult, not raw provider responses or exceptions
    (except for unexpected programmer errors).
    """

    success: bool = Field(
        ...,
        description="Whether the tool operation completed successfully.",
    )
    tool_name: str = Field(
        ...,
        min_length=1,
        description="Name of the tool that produced this result.",
    )
    result: dict[str, Any] | None = Field(
        default=None,
        description="Business output on success. None on expected failures.",
    )
    error_code: str | None = Field(
        default=None,
        description=(
            "Failure categorization: tool_not_found, invalid_input, "
            "authentication_failed, external_api_failure, timeout, etc."
        ),
    )
    message: str | None = Field(
        default=None,
        description="Human-readable message for success or failure.",
    )
