"""Dry-run-first public synthetic image probe for official Qwen vision."""

from __future__ import annotations

import argparse
import base64
import struct
import zlib

from pydantic import BaseModel, ConfigDict, Field

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.schemas import (
    LlmImageDetail,
    LlmImageInput,
    LlmImageMediaType,
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
)
from cumcm_agent.llm.structured import generate_structured


class QwenProbeResult(BaseModel):
    """Minimal structured result for the synthetic black-square image."""

    model_config = ConfigDict(extra="forbid")

    black_square_visible: bool
    background_color: str = Field(min_length=1)


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    payload = chunk_type + data
    return (
        struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)
    )


def build_probe_png() -> bytes:
    """Return a deterministic 64x64 white PNG with a centered black square."""

    width = height = 64
    rows: list[bytes] = []
    for y in range(height):
        pixels = bytearray()
        for x in range(width):
            is_black = 16 <= x < 48 and 16 <= y < 48
            value = 0 if is_black else 255
            pixels.extend((value, value, value))
        rows.append(b"\x00" + bytes(pixels))
    raw = b"".join(rows)
    return b"".join(
        [
            b"\x89PNG\r\n\x1a\n",
            _png_chunk(
                b"IHDR",
                struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0),
            ),
            _png_chunk(b"IDAT", zlib.compress(raw, level=9)),
            _png_chunk(b"IEND", b""),
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Plan or execute a public synthetic Qwen vision probe."
    )
    parser.add_argument("--model", default="qwen3.7-flash")
    parser.add_argument(
        "--base-url",
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
    )
    parser.add_argument("--api-key-env", default="DASHSCOPE_API_KEY")
    parser.add_argument("--execute", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = LlmSettings.qwen_defaults(
        model=args.model,
        base_url=args.base_url,
        api_key_env=args.api_key_env,
        default_max_output_tokens=256,
    )

    print("Provider: qwen")
    print(f"Model: {settings.model}")
    print(f"Endpoint: {settings.chat_completions_url}")
    print(f"API key environment: {settings.api_key_env}")
    print("Input: generated 64x64 white PNG with a centered black square")
    print("Private corpus data: not used")

    if not args.execute:
        print("Dry run only. Re-run with --execute to send one Qwen request.")
        return 0

    provider = build_llm_provider(settings)
    request = LlmRequest(
        messages=[
            LlmMessage(
                role=LlmMessageRole.USER,
                content=(
                    "Inspect the synthetic image and return JSON. State whether a centered "
                    "black square is visible and identify the background color."
                ),
            )
        ],
        images=[
            LlmImageInput(
                media_type=LlmImageMediaType.PNG,
                data_base64=base64.b64encode(build_probe_png()).decode("ascii"),
                detail=LlmImageDetail.LOW,
                source_name="qwen-public-black-square-probe.png",
            )
        ],
        model=settings.model,
        max_output_tokens=256,
        metadata={"probe": "qwen-public-image-v1"},
    )
    result = generate_structured(provider, request, QwenProbeResult)
    print(f"Provider request ID: {result.raw_response.provider_request_id or 'not returned'}")
    print(f"Returned model: {result.raw_response.model}")
    print(f"Black square visible: {result.data.black_square_visible}")
    print(f"Background color: {result.data.background_color}")
    print(f"Input tokens: {result.raw_response.usage.input_tokens}")
    print(f"Output tokens: {result.raw_response.usage.output_tokens}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
