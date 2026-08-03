"""Dry-run-first synthetic probe for the generic third-party Codex bridge."""

from __future__ import annotations

import argparse
import base64

from pydantic import BaseModel, ConfigDict, Field

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.qwen_cli import build_probe_png
from cumcm_agent.llm.schemas import (
    LlmImageDetail,
    LlmImageInput,
    LlmImageMediaType,
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
)
from cumcm_agent.llm.structured import generate_structured


class ThirdPartyCodexProbeResult(BaseModel):
    """Minimal structured result for the synthetic black-square image."""

    model_config = ConfigDict(extra="forbid")

    black_square_visible: bool
    background_color: str = Field(min_length=1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Plan or execute a public synthetic third-party Codex probe."
    )
    parser.add_argument("--model", default="gpt-5.6-sol")
    parser.add_argument("--api-key-env", default="CODEX_API_KEY")
    parser.add_argument("--codex-executable", default="codex")
    parser.add_argument("--codex-profile")
    parser.add_argument("--execute", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = LlmSettings.third_party_codex_defaults(
        model=args.model,
        api_key_env=args.api_key_env,
        codex_executable=args.codex_executable,
        codex_profile=args.codex_profile,
        default_max_output_tokens=256,
        timeout_seconds=180,
    )
    print("Provider: third_party_codex")
    print(f"Model claim: {settings.model}")
    print(f"Transport: {settings.codex_executable} exec")
    print(f"Codex config profile: {settings.codex_profile or 'base user config'}")
    print(f"API key environment: {settings.api_key_env}")
    print("Gateway URL and headers: loaded by Codex from user config.toml")
    print("Input: generated 64x64 white PNG with a centered black square")
    print("Private corpus data: not used")

    if not args.execute:
        print("Dry run only. Re-run with --execute to send one Codex CLI request.")
        return 0

    provider = build_llm_provider(settings)
    request = LlmRequest(
        messages=[
            LlmMessage(
                role=LlmMessageRole.USER,
                content=(
                    "Inspect the synthetic image. State whether a centered black square "
                    "is visible and identify the background color."
                ),
            )
        ],
        images=[
            LlmImageInput(
                media_type=LlmImageMediaType.PNG,
                data_base64=base64.b64encode(build_probe_png()).decode("ascii"),
                detail=LlmImageDetail.LOW,
                source_name="third-party-codex-public-black-square-probe.png",
            )
        ],
        model=settings.model,
        max_output_tokens=256,
        metadata={"probe": "third-party-codex-public-image-v1"},
    )
    result = generate_structured(provider, request, ThirdPartyCodexProbeResult)
    print(f"Returned model claim: {result.raw_response.model}")
    print(f"Black square visible: {result.data.black_square_visible}")
    print(f"Background color: {result.data.background_color}")
    print(f"Codex client: {result.raw_response.metadata['codex_client_version']}")
    print("Token usage: unavailable through output-last-message transport")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
