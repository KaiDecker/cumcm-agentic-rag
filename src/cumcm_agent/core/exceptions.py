"""Application-specific exception hierarchy."""

from __future__ import annotations


class CumcmAgentError(Exception):
    """Base exception for expected application errors."""


class ConfigurationError(CumcmAgentError):
    """Raised when application configuration is invalid."""


class ExternalServiceError(CumcmAgentError):
    """Raised when an external service request fails."""


class ValidationFailure(CumcmAgentError):
    """Raised when structured application data fails validation."""
