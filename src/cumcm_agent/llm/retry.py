"""Deterministic retry-delay helpers for LLM providers."""

from __future__ import annotations

from collections.abc import Mapping
from email.utils import parsedate_to_datetime
from math import isfinite

from cumcm_agent.llm.config import LlmSettings


def retry_delay_seconds(settings: LlmSettings, retry_number: int) -> float:
    """Return bounded exponential delay for a one-based retry number."""

    if retry_number < 1:
        raise ValueError("retry_number must be at least 1")
    delay = settings.initial_retry_delay_seconds * (settings.retry_multiplier ** (retry_number - 1))
    return min(delay, settings.max_retry_delay_seconds)


def parse_retry_after_seconds(
    headers: Mapping[str, str],
    *,
    now_timestamp: float | None = None,
) -> float | None:
    """Parse an HTTP Retry-After value as seconds or an HTTP date."""

    value = next(
        (item for key, item in headers.items() if key.lower() == "retry-after"),
        None,
    )
    if value is None:
        return None

    stripped = value.strip()
    try:
        seconds = float(stripped)
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(stripped)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            return None
        if now_timestamp is None:
            from time import time

            now_timestamp = time()
        seconds = retry_at.timestamp() - now_timestamp

    if not isfinite(seconds):
        return None
    return max(0.0, seconds)
