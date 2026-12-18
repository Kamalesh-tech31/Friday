"""
Tests for service layer exception hierarchy.
"""

import pytest

from friday.exceptions.service import (
    AuthenticationError,
    ProviderError,
    ServiceError,
    TimeoutError,
    ValidationError,
)


class TestServiceErrorHierarchy:
    """Verify exception inheritance and basic properties."""

    def test_service_error_is_exception(self):
        """ServiceError inherits from Exception."""
        assert issubclass(ServiceError, Exception)

    def test_authentication_error_inherits_from_service_error(self):
        """AuthenticationError inherits from ServiceError."""
        assert issubclass(AuthenticationError, ServiceError)

    def test_provider_error_inherits_from_service_error(self):
        """ProviderError inherits from ServiceError."""
        assert issubclass(ProviderError, ServiceError)

    def test_validation_error_inherits_from_service_error(self):
        """ValidationError inherits from ServiceError."""
        assert issubclass(ValidationError, ServiceError)

    def test_timeout_error_inherits_from_service_error(self):
        """TimeoutError inherits from ServiceError."""
        assert issubclass(TimeoutError, ServiceError)

    def test_authentication_error_can_be_raised_and_caught(self):
        """AuthenticationError can be raised and caught as ServiceError."""
        with pytest.raises(ServiceError):
            raise AuthenticationError("Credentials missing")

    def test_provider_error_can_be_raised_and_caught(self):
        """ProviderError can be raised and caught as ServiceError."""
        with pytest.raises(ServiceError):
            raise ProviderError("API error")

    def test_validation_error_can_be_raised_and_caught(self):
        """ValidationError can be raised and caught as ServiceError."""
        with pytest.raises(ServiceError):
            raise ValidationError("Invalid input")

    def test_timeout_error_can_be_raised_and_caught(self):
        """TimeoutError can be raised and caught as ServiceError."""
        with pytest.raises(ServiceError):
            raise TimeoutError("Request timeout")

    def test_exceptions_preserve_messages(self):
        """Exceptions preserve their messages."""
        msg = "Test authentication failure"
        with pytest.raises(AuthenticationError, match=msg):
            raise AuthenticationError(msg)

    def test_specific_exception_can_be_caught_specifically(self):
        """Specific exceptions can be caught by their own type."""
        with pytest.raises(AuthenticationError):
            raise AuthenticationError("Specific error")

        # ProviderError should not be caught as AuthenticationError
        with pytest.raises(ProviderError):
            raise ProviderError("Different error")
