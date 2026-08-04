"""Tests for visual-enhancement CLI routing overrides."""

from __future__ import annotations

from cumcm_agent.ingestion.visual_enhancement_cli import _route, build_parser
from cumcm_agent.llm.routing import LlmRouteSource


def test_explicit_provider_timeout_override() -> None:
    args = build_parser().parse_args(
        [
            "--provider",
            "third_party_codex",
            "--timeout-seconds",
            "300",
        ]
    )

    route = _route(args)

    assert route.source is LlmRouteSource.EXPLICIT
    assert route.settings.timeout_seconds == 300.0


def test_profile_timeout_override() -> None:
    args = build_parser().parse_args(
        [
            "--profile",
            "third_party_codex",
            "--timeout-seconds",
            "300",
        ]
    )

    route = _route(args)

    assert route.settings.timeout_seconds == 300.0


def test_explicit_provider_keeps_default_timeout_without_override() -> None:
    args = build_parser().parse_args(["--provider", "third_party_codex"])

    route = _route(args)

    assert route.settings.timeout_seconds == 60.0
