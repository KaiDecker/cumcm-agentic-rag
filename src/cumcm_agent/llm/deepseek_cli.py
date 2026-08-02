"""Explicit opt-in DeepSeek text smoke test."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import LlmError
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.schemas import (
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponseFormat,
)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prompt",
        default="Reply with one concise sentence confirming the API is reachable.",
    )
    parser.add_argument("--json", action="store_true", help="Request a JSON object response.")
    parser.add_argument(
        "--max-output-tokens",
        type=int,
        default=None,
        help="Override CUMCM_LLM_DEFAULT_MAX_OUTPUT_TOKENS for this request.",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually send the billable request. Without this flag only the plan is printed.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Print a safe plan or execute one explicit DeepSeek request."""

    args = build_parser().parse_args(argv)
    settings = LlmSettings()
    max_output_tokens = args.max_output_tokens or settings.default_max_output_tokens

    print(f"Provider: {settings.provider}")
    print(f"Model: {settings.model}")
    print(f"Endpoint: {settings.chat_completions_url}")
    print(f"Max output tokens: {max_output_tokens}")

    if not args.execute:
        print("Dry run only. Re-run with --execute to send one billable request.")
        return 0

    try:
        provider = build_llm_provider(settings)
        response = provider.generate(
            LlmRequest(
                messages=[
                    LlmMessage(role=LlmMessageRole.USER, content=args.prompt),
                ],
                response_format=(
                    LlmResponseFormat.JSON_OBJECT if args.json else LlmResponseFormat.TEXT
                ),
                max_output_tokens=max_output_tokens,
                metadata={"purpose": "manual_smoke_test"},
            )
        )
    except LlmError as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    summary = {
        "request_id": str(response.request_id),
        "provider": response.provider.value,
        "model": response.model,
        "provider_request_id": response.provider_request_id,
        "finish_reason": response.finish_reason,
        "attempt_count": response.attempt_count,
        "latency_ms": response.latency_ms,
        "usage": response.usage.model_dump(),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    print(response.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
