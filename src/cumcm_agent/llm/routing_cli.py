"""Inspect capability routes without resolving keys or sending requests."""

from __future__ import annotations

import argparse

from cumcm_agent.llm.exceptions import LlmError
from cumcm_agent.llm.routing import (
    LlmCapability,
    LlmProfile,
    LlmRoutingSettings,
    resolve_llm_route,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Show text and vision provider routes without API calls."
    )
    parser.add_argument(
        "--profile",
        choices=[profile.value for profile in LlmProfile],
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    routing = LlmRoutingSettings()
    if args.profile is not None:
        routing = LlmRoutingSettings.model_validate(
            {
                **routing.model_dump(mode="python"),
                "profile": args.profile,
            }
        )

    print(f"Configured profile: {routing.profile.value}")
    try:
        for capability in LlmCapability:
            route = resolve_llm_route(capability, routing)
            print(f"{capability.value.title()} route:")
            print(f"  profile: {route.profile_label}")
            print(f"  source: {route.source.value}")
            print(f"  provider: {route.settings.provider}")
            print(f"  model: {route.settings.model}")
            print(f"  endpoint: {route.endpoint}")
            print(f"  API key environment: {route.settings.api_key_env}")
            print(f"  default maximum output tokens: {route.settings.default_max_output_tokens}")
    except LlmError as exc:
        print(f"Routing error: {exc}")
        return 1

    print("API keys were not resolved and no request was sent.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
