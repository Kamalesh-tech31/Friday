"""
Service layer exception hierarchy for Friday.

Services raise these internal exceptions.
Tools translate them into ToolResult error codes.
"""


class ServiceError(Exception):
    """
    Base exception for service layer errors.

    Raised when a service operation fails.
    Tools catch this and convert to ToolResult.
    """

    pass


class AuthenticationError(ServiceError):
    """
    Authentication or credential error.

    Raised when:
    - credentials are missing or invalid
    - OAuth token is expired
    - authentication scope is insufficient
    - session is unauthorized
    """

    pass


class ProviderError(ServiceError):
    """
    External provider API error.

    Raised when:
    - provider API returns an error response
    - provider is unavailable
    - provider response is malformed
    - provider returns unexpected data
    """

    pass


class ValidationError(ServiceError):
    """
    Input validation error.

    Raised when:
    - inputs to a service method are invalid
    - provider-specific validation fails
    - required fields are missing
    """

    pass


class TimeoutError(ServiceError):
    """
    Request timeout error.

    Raised when:
    - service operation exceeds time limit
    - network call times out
    - provider takes too long to respond
    """

    pass
