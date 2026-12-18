"""
Read emails tool for Friday.

Capability: Retrieve and rank emails from Gmail.
"""

from typing import Any

from friday.exceptions.service import (
    AuthenticationError,
    ProviderError,
    ServiceError,
    TimeoutError,
    ValidationError,
)
from friday.schemas.tool_result import ToolResult
from friday.services.email_priority import EmailPriorityService
from friday.services.provider.gmail_service import GmailService


class ReadEmailsTool:
    """
    Read emails from Gmail and rank by priority.

    Accepts:
        {
            "limit": 20,
            "unread_only": false
        }

    Returns:
        ToolResult with ranked emails in result field
    """

    def __init__(
        self,
        gmail_service: GmailService,
        priority_service: EmailPriorityService,
    ):
        """
        Initialize ReadEmailsTool.

        Args:
            gmail_service: GmailService instance for Gmail access
            priority_service: EmailPriorityService for priority ranking
        """
        self.gmail_service = gmail_service
        self.priority_service = priority_service

    def __call__(self, input_data: dict[str, Any]) -> ToolResult:
        """
        Execute the read emails capability.

        Args:
            input_data: Dictionary with optional keys:
                - limit (int): Max emails to fetch (default 20)
                - unread_only (bool): Fetch only unread (default False)

        Returns:
            ToolResult with ranked emails or error
        """
        return self.execute(input_data)

    def execute(self, input_data: dict[str, Any]) -> ToolResult:
        """
        Execute the read emails capability.

        Args:
            input_data: Dictionary with tool inputs

        Returns:
            ToolResult with ranked emails or error
        """
        # Validate input
        if not isinstance(input_data, dict):
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="invalid_input",
                message="Input must be a dictionary",
            )

        try:
            # Extract parameters with defaults
            limit = input_data.get("limit", 20)
            unread_only = input_data.get("unread_only", False)

            # Call Gmail service
            emails = self.gmail_service.list_emails(
                limit=limit,
                unread_only=unread_only,
            )

            # Rank emails by priority
            ranked_emails = self.priority_service.rank_emails(emails)

            return ToolResult(
                success=True,
                tool_name="read_emails",
                result={
                    "emails": ranked_emails,
                    "count": len(ranked_emails),
                },
                message=f"Retrieved and ranked {len(ranked_emails)} emails",
            )

        except AuthenticationError as e:
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="authentication_failed",
                message="Gmail authentication failed",
            )

        except ValidationError as e:
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="invalid_input",
                message=f"Invalid input: {str(e)}",
            )

        except TimeoutError as e:
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="timeout",
                message="Email retrieval timed out",
            )

        except ProviderError as e:
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="external_api_failure",
                message="Unable to retrieve emails from Gmail",
            )

        except ServiceError as e:
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="external_api_failure",
                message="Email service error",
            )

        except Exception as e:
            return ToolResult(
                success=False,
                tool_name="read_emails",
                result=None,
                error_code="external_api_failure",
                message="Unexpected error during email retrieval",
            )
