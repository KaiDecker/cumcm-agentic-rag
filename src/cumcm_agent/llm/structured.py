"""Typed JSON validation above portable provider structured-output modes."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from cumcm_agent.llm.exceptions import LlmCapabilityError, LlmStructuredOutputError
from cumcm_agent.llm.protocols import LlmProvider
from cumcm_agent.llm.schemas import (
    LlmJsonSchema,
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


def _schema_name(response_model: type[BaseModel]) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_-]+", "_", response_model.__name__).strip("_")
    return (normalized or "structured_response")[:64]


def generate_structured(
    provider: LlmProvider,
    request: LlmRequest,
    response_model: type[StructuredModel],
) -> StructuredLlmResult[StructuredModel]:
    """Request the strongest declared JSON mode and validate it locally."""

    schema_definition = response_model.model_json_schema()
    if provider.capabilities.json_schema_output:
        instruction = "Return only data matching the requested JSON Schema."
        enriched_request = request.model_copy(
            update={
                "messages": [
                    LlmMessage(role=LlmMessageRole.SYSTEM, content=instruction),
                    *request.messages,
                ],
                "response_format": LlmResponseFormat.JSON_SCHEMA,
                "json_schema": LlmJsonSchema(
                    name=_schema_name(response_model),
                    schema_definition=schema_definition,
                    strict=True,
                ),
            }
        )
    else:
        if not provider.capabilities.json_object_output:
            raise LlmCapabilityError(
                "provider does not declare structured JSON output support",
                provider=provider.name.value,
                model=request.model,
            )
        schema_json = json.dumps(
            schema_definition,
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
                "json_schema": None,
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
