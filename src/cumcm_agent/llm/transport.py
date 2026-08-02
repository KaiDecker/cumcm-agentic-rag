"""Minimal injectable JSON-over-HTTP transport for provider adapters."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class HttpTransportError(RuntimeError):
    """The underlying HTTP request failed before a response was available."""


@dataclass(frozen=True, slots=True)
class JsonHttpResponse:
    """Provider HTTP response retained as safe status, headers, and bytes."""

    status_code: int
    headers: Mapping[str, str]
    body: bytes

    def json(self) -> Any:
        """Decode the response body as UTF-8 JSON."""

        return json.loads(self.body.decode("utf-8"))


class JsonHttpTransport(Protocol):
    """Injectable synchronous JSON POST transport."""

    def post_json(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> JsonHttpResponse:
        """POST one JSON payload and return the complete HTTP response."""

        ...


class UrllibJsonHttpTransport:
    """Standard-library implementation used by the DeepSeek adapter."""

    user_agent = "cumcm-agentic-rag/0.1"

    def post_json(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
        timeout_seconds: float,
    ) -> JsonHttpResponse:
        """POST compact UTF-8 JSON without following provider-specific SDK behavior."""

        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        request_headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": self.user_agent,
            **dict(headers),
        }
        request = Request(url=url, data=body, headers=request_headers, method="POST")

        try:
            with urlopen(request, timeout=timeout_seconds) as response:
                return JsonHttpResponse(
                    status_code=response.status,
                    headers={str(key): str(value) for key, value in response.headers.items()},
                    body=response.read(),
                )
        except HTTPError as exc:
            return JsonHttpResponse(
                status_code=exc.code,
                headers=(
                    {str(key): str(value) for key, value in exc.headers.items()}
                    if exc.headers is not None
                    else {}
                ),
                body=exc.read(),
            )
        except OSError as exc:
            raise HttpTransportError(str(exc)) from exc
