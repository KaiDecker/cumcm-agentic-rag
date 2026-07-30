"""Tests for structured logging."""

from __future__ import annotations

import json
from typing import Any

from cumcm_agent.core.logging import configure_logging, get_logger


def _last_json_line(output: str) -> dict[str, Any]:
    lines = [line for line in output.splitlines() if line.strip()]
    assert lines, "Expected at least one log line."
    return json.loads(lines[-1])


def test_json_logging_contains_structured_fields(capsys: Any) -> None:
    configure_logging(log_level="INFO", log_format="json")

    logger = get_logger("test.logger")
    logger.info("core_ready", component="configuration", item_count=3)

    payload = _last_json_line(capsys.readouterr().out)

    assert payload["event"] == "core_ready"
    assert payload["component"] == "configuration"
    assert payload["item_count"] == 3
    assert payload["level"] == "info"
    assert payload["logger"] == "test.logger"
    assert "timestamp" in payload


def test_logging_redacts_nested_secrets(capsys: Any) -> None:
    configure_logging(log_level="INFO", log_format="json")

    logger = get_logger("security.test")
    logger.info(
        "credentials_received",
        api_key="do-not-print",
        provider={
            "access_token": "also-secret",
            "token_usage": 128,
        },
    )

    payload = _last_json_line(capsys.readouterr().out)

    assert payload["api_key"] == "***REDACTED***"
    assert payload["provider"]["access_token"] == "***REDACTED***"
    assert payload["provider"]["token_usage"] == 128


def test_log_level_filters_debug_messages(capsys: Any) -> None:
    configure_logging(log_level="INFO", log_format="json")

    logger = get_logger("level.test")
    logger.debug("hidden_debug_event")
    logger.info("visible_info_event")

    output = capsys.readouterr().out

    assert "hidden_debug_event" not in output
    assert "visible_info_event" in output
