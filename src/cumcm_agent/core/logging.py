"""Structured logging configuration."""

from __future__ import annotations

import logging
import sys
from collections.abc import Mapping
from typing import Any, Literal

import structlog
from structlog.typing import EventDict, Processor

LogFormat = Literal["console", "json"]

_REDACTED = "***REDACTED***"

_EXACT_SENSITIVE_KEYS = {
    "authorization",
    "cookie",
    "password",
    "secret",
    "access_token",
    "refresh_token",
    "api_key",
}

_SENSITIVE_SUFFIXES = (
    "_api_key",
    "_password",
    "_secret",
    "_access_token",
    "_refresh_token",
)


def _is_sensitive_key(key: object) -> bool:
    normalized = str(key).strip().lower().replace("-", "_")

    return normalized in _EXACT_SENSITIVE_KEYS or normalized.endswith(_SENSITIVE_SUFFIXES)


def _redact_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: _REDACTED if _is_sensitive_key(key) else _redact_value(nested_value)
            for key, nested_value in value.items()
        }

    if isinstance(value, list):
        return [_redact_value(item) for item in value]

    if isinstance(value, tuple):
        return tuple(_redact_value(item) for item in value)

    return value


def redact_sensitive_data(
    logger: Any,
    method_name: str,
    event_dict: EventDict,
) -> EventDict:
    """Redact common credential fields before rendering a log event."""

    del logger, method_name

    return {
        key: _REDACTED if _is_sensitive_key(key) else _redact_value(value)
        for key, value in event_dict.items()
    }


def _resolve_log_level(log_level: str) -> int:
    normalized = log_level.strip().upper()
    resolved = logging.getLevelName(normalized)

    if not isinstance(resolved, int):
        raise ValueError(f"Unsupported log level: {log_level}")

    return resolved


def configure_logging(
    *,
    log_level: str = "INFO",
    log_format: LogFormat = "console",
) -> None:
    """Configure structlog and the standard library logging system."""

    level = _resolve_log_level(log_level)

    timestamper = structlog.processors.TimeStamper(fmt="iso", utc=True)

    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.ExtraAdder(),
        redact_sensitive_data,
        timestamper,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]

    renderer: Processor

    if log_format == "json":
        renderer = structlog.processors.JSONRenderer()
    elif log_format == "console":
        renderer = structlog.dev.ConsoleRenderer(colors=sys.stdout.isatty())
    else:
        raise ValueError(f"Unsupported log format: {log_format}")

    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        external_logger = logging.getLogger(logger_name)
        external_logger.handlers.clear()
        external_logger.propagate = True

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.stdlib.BoundLogger:
    """Return a structured logger."""

    return structlog.stdlib.get_logger(name)


def bind_log_context(**values: object) -> None:
    """Bind values to the current asynchronous logging context."""

    structlog.contextvars.bind_contextvars(**values)


def clear_log_context() -> None:
    """Clear values bound to the current logging context."""

    structlog.contextvars.clear_contextvars()
