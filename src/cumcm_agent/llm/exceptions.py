"""Typed failures for provider-neutral LLM operations."""

from __future__ import annotations


class LlmError(RuntimeError):
    """Base error carrying safe provider metadata and retryability."""

    def __init__(
        self,
        message: str,
        *,
        provider: str | None = None,
        model: str | None = None,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.model = model
        self.status_code = status_code
        self.retryable = retryable


class LlmConfigurationError(LlmError):
    """Provider configuration is missing or inconsistent."""


class LlmCapabilityError(LlmError):
    """A request needs a capability not declared by the provider."""


class LlmAuthenticationError(LlmError):
    """The configured API credential was rejected."""


class LlmInsufficientBalanceError(LlmError):
    """The provider account does not have enough prepaid balance."""


class LlmInvalidRequestError(LlmError):
    """The provider rejected request syntax or parameters."""


class LlmRateLimitError(LlmError):
    """The provider rejected the request because of rate limits."""


class LlmServerError(LlmError):
    """The provider returned a retryable server-side failure."""


class LlmTransportError(LlmError):
    """The HTTP transport failed before a valid provider response arrived."""


class LlmResponseError(LlmError):
    """The provider response could not be normalized safely."""


class LlmStructuredOutputError(LlmResponseError):
    """Generated JSON did not validate against the requested schema."""
