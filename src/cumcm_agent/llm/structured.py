"""Client-side typed JSON validation above provider JSON-object mode."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from cumcm_agent.llm.exceptions import LlmCapabilityError, LlmStructuredOutputError
from cumcm_agent.llm.protocols import LlmProvider
from cumcm_agent.llm.schemas import (
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponse,
    LlmResponseFormat,
)

StructuredModel = TypeVar("StructuredModel", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class StructuredLlmResult(Generic[StructuredModel]):
    """Validated data paired with its normalized raw LLM response."""

    data: StructuredModel
    raw_response: LlmResponse


def generate_structured(
    provider: LlmProvider,
    request: LlmRequest,
    response_model: type[StructuredModel],
) -> StructuredLlmResult[StructuredModel]:
    """Request JSON-object mode and validate the result with a Pydantic model."""

    if not provider.capabilities.json_object_output:
        raise LlmCapabilityError(
            "provider does not declare JSON-object output support",
            provider=provider.name.value,
            model=request.model,
        )

    schema_json = json.dumps(
        response_model.model_json_schema(),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    instruction = (
        "Return only one valid JSON object. Do not use Markdown fences or explanatory text. "
        f"The JSON object must match this JSON Schema: {schema_json}"
    )
    enriched_request = request.model_copy(
        update={
            "messages": [
                LlmMessage(role=LlmMessageRole.SYSTEM, content=instruction),
                *request.messages,
            ],
            "response_format": LlmResponseFormat.JSON_OBJECT,
        }
    )

    raw_response = provider.generate(enriched_request)
    try:
        payload = json.loads(raw_response.text)
    except json.JSONDecodeError as exc:
        raise LlmStructuredOutputError(
            "provider returned invalid JSON",
            provider=provider.name.value,
            model=raw_response.model,
        ) from exc

    if not isinstance(payload, dict):
        raise LlmStructuredOutputError(
            "structured output must be a JSON object",
            provider=provider.name.value,
            model=raw_response.model,
        )

    try:
        data = response_model.model_validate(payload)
    except ValidationError as exc:
        raise LlmStructuredOutputError(
            "JSON object failed the requested response schema",
            provider=provider.name.value,
            model=raw_response.model,
        ) from exc

    return StructuredLlmResult(data=data, raw_response=raw_response)
