"""Provider-neutral LLM interfaces and text adapters."""

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.deepseek import DeepSeekProvider
from cumcm_agent.llm.exceptions import (
    LlmAuthenticationError,
    LlmCapabilityError,
    LlmConfigurationError,
    LlmError,
    LlmInsufficientBalanceError,
    LlmInvalidRequestError,
    LlmRateLimitError,
    LlmResponseError,
    LlmServerError,
    LlmStructuredOutputError,
    LlmTransportError,
)
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.fake import FakeProvider
from cumcm_agent.llm.protocols import LlmProvider
from cumcm_agent.llm.schemas import (
    LlmMessage,
    LlmMessageRole,
    LlmProviderName,
    LlmRequest,
    LlmResponse,
    LlmResponseFormat,
    LlmUsage,
    ModelCapabilities,
)
from cumcm_agent.llm.structured import StructuredLlmResult, generate_structured

__all__ = [
    "DeepSeekProvider",
    "FakeProvider",
    "LlmAuthenticationError",
    "LlmCapabilityError",
    "LlmConfigurationError",
    "LlmError",
    "LlmInsufficientBalanceError",
    "LlmInvalidRequestError",
    "LlmMessage",
    "LlmMessageRole",
    "LlmProvider",
    "LlmProviderName",
    "LlmRateLimitError",
    "LlmRequest",
    "LlmResponse",
    "LlmResponseError",
    "LlmResponseFormat",
    "LlmServerError",
    "LlmSettings",
    "LlmStructuredOutputError",
    "LlmTransportError",
    "LlmUsage",
    "ModelCapabilities",
    "StructuredLlmResult",
    "build_llm_provider",
    "generate_structured",
]
