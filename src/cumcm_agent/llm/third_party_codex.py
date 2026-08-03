"""Generic third-party Codex CLI bridge for text and image requests."""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Protocol

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import (
    LlmAuthenticationError,
    LlmConfigurationError,
    LlmError,
    LlmInvalidRequestError,
    LlmRateLimitError,
    LlmResponseError,
    LlmTransportError,
)
from cumcm_agent.llm.schemas import (
    LlmImageMediaType,
    LlmProviderName,
    LlmRequest,
    LlmResponse,
    LlmResponseFormat,
    LlmUsage,
    ModelCapabilities,
)


@dataclass(frozen=True, slots=True)
class CodexCliExecution:
    """Captured result from one local Codex CLI process."""

    returncode: int
    stdout: str
    stderr: str


class CodexCliRunner(Protocol):
    """Injectable process boundary used by the bridge and unit tests."""

    def run(
        self,
        command: Sequence[str],
        *,
        cwd: Path,
        input_text: str,
        env: Mapping[str, str],
        timeout_seconds: float,
    ) -> CodexCliExecution:
        """Run one non-interactive Codex command."""

        ...

    def version(
        self,
        executable: str,
        *,
        env: Mapping[str, str],
        timeout_seconds: float,
    ) -> str | None:
        """Return a safe client version string when available."""

        ...


class SubprocessCodexCliRunner:
    """Production process runner for the installed Codex executable."""

    def run(
        self,
        command: Sequence[str],
        *,
        cwd: Path,
        input_text: str,
        env: Mapping[str, str],
        timeout_seconds: float,
    ) -> CodexCliExecution:
        completed = subprocess.run(
            list(command),
            cwd=cwd,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=dict(env),
            timeout=timeout_seconds,
            check=False,
        )
        return CodexCliExecution(
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

    def version(
        self,
        executable: str,
        *,
        env: Mapping[str, str],
        timeout_seconds: float,
    ) -> str | None:
        try:
            completed = subprocess.run(
                [executable, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=dict(env),
                timeout=min(timeout_seconds, 10.0),
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if completed.returncode != 0:
            return None
        normalized = completed.stdout.strip() or completed.stderr.strip()
        return normalized[:200] or None


ExecutableResolver = Callable[[str], str | None]
ClockFunction = Callable[[], float]

_MEDIA_SUFFIXES = {
    LlmImageMediaType.PNG: ".png",
    LlmImageMediaType.JPEG: ".jpg",
    LlmImageMediaType.WEBP: ".webp",
    LlmImageMediaType.GIF: ".gif",
}
_SECRET_PATTERN = re.compile(r"(?i)\b(sk-[A-Za-z0-9_-]{6,})\b")


class ThirdPartyCodexProvider:
    """Delegate model transport compatibility to a configured Codex CLI."""

    def __init__(
        self,
        settings: LlmSettings,
        *,
        runner: CodexCliRunner | None = None,
        executable_resolver: ExecutableResolver = shutil.which,
        clock: ClockFunction = perf_counter,
    ) -> None:
        if settings.provider != "third_party_codex":
            raise ValueError("ThirdPartyCodexProvider requires provider='third_party_codex'")
        self.settings = settings
        self._runner = runner or SubprocessCodexCliRunner()
        self._executable_resolver = executable_resolver
        self._clock = clock

    @property
    def name(self) -> LlmProviderName:
        """Return generic third-party provenance."""

        return LlmProviderName.THIRD_PARTY_CODEX

    @property
    def capabilities(self) -> ModelCapabilities:
        """Declare the Codex CLI features used by this bridge."""

        return ModelCapabilities(
            text_input=True,
            image_input=True,
            json_object_output=True,
            json_schema_output=True,
            tool_calling=False,
            reasoning=True,
        )

    def generate(self, request: LlmRequest) -> LlmResponse:
        """Run one isolated non-interactive Codex request."""

        if request.temperature is not None:
            raise LlmInvalidRequestError(
                "Codex CLI bridge does not expose a portable temperature control",
                provider=self.name.value,
                model=request.model or self.settings.model,
            )

        executable = self._executable_resolver(self.settings.codex_executable)
        if executable is None:
            raise LlmConfigurationError(
                f"Codex executable was not found: {self.settings.codex_executable}",
                provider=self.name.value,
                model=request.model or self.settings.model,
            )

        api_key = self.settings.resolve_api_key().get_secret_value()
        child_env = os.environ.copy()
        child_env[self.settings.api_key_env] = api_key
        model = request.model or self.settings.model
        started = self._clock()

        with tempfile.TemporaryDirectory(prefix="cumcm-codex-bridge-") as temporary:
            workspace = Path(temporary)
            image_paths = self._write_images(request, workspace)
            output_path = workspace / "final-response.txt"
            schema_path = self._write_schema(request, workspace)
            command = self._build_command(
                executable=executable,
                model=model,
                workspace=workspace,
                output_path=output_path,
                schema_path=schema_path,
                image_paths=image_paths,
            )
            client_version = self._runner.version(
                executable,
                env=child_env,
                timeout_seconds=self.settings.timeout_seconds,
            )
            try:
                execution = self._runner.run(
                    command,
                    cwd=workspace,
                    input_text=self._build_prompt(request),
                    env=child_env,
                    timeout_seconds=self.settings.timeout_seconds,
                )
            except subprocess.TimeoutExpired as exc:
                raise LlmTransportError(
                    "third-party Codex CLI request timed out",
                    provider=self.name.value,
                    model=model,
                    retryable=True,
                ) from exc
            except OSError as exc:
                raise LlmTransportError(
                    "third-party Codex CLI process could not be started",
                    provider=self.name.value,
                    model=model,
                    retryable=False,
                ) from exc

            latency_ms = max(0, round((self._clock() - started) * 1000))
            if execution.returncode != 0:
                self._raise_process_error(execution, model=model)
            if not output_path.is_file():
                raise LlmResponseError(
                    "Codex CLI did not write the requested final-message file",
                    provider=self.name.value,
                    model=model,
                )
            text = output_path.read_text(encoding="utf-8").strip()
            if not text:
                raise LlmResponseError(
                    "Codex CLI returned an empty final message",
                    provider=self.name.value,
                    model=model,
                )

        return LlmResponse(
            request_id=request.request_id,
            provider=self.name,
            model=model,
            text=text,
            finish_reason="completed",
            usage=LlmUsage(),
            attempt_count=1,
            latency_ms=latency_ms,
            metadata={
                "transport": "codex_exec",
                "official_openai": False,
                "third_party_gateway": True,
                "gateway_configuration": "codex_user_config",
                "codex_client_version": client_version or "unavailable",
                "codex_profile": self.settings.codex_profile or "base",
                "sandbox": "read-only",
                "approval_policy": "never",
                "ephemeral": True,
                "shell_tools_enabled": False,
                "apps_enabled": False,
                "hooks_enabled": False,
                "web_search": "disabled",
                "image_count": len(request.images),
                "output_schema_applied": schema_path is not None,
                "token_usage_available": False,
                "requested_max_output_tokens": request.max_output_tokens,
            },
        )

    def _build_command(
        self,
        *,
        executable: str,
        model: str,
        workspace: Path,
        output_path: Path,
        schema_path: Path | None,
        image_paths: list[Path],
    ) -> list[str]:
        command = [
            executable,
            "--ask-for-approval",
            "never",
            "exec",
            "--ephemeral",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--color",
            "never",
            "--cd",
            str(workspace),
            "--output-last-message",
            str(output_path),
            "--model",
            model,
            "--config",
            "features.shell_tool=false",
            "--config",
            "features.unified_exec=false",
            "--config",
            "features.multi_agent=false",
            "--config",
            "features.apps=false",
            "--config",
            "features.hooks=false",
            "--config",
            'web_search="disabled"',
        ]
        if self.settings.codex_profile is not None:
            command.extend(["--profile", self.settings.codex_profile])
        if schema_path is not None:
            command.extend(["--output-schema", str(schema_path)])
        for image_path in image_paths:
            command.extend(["--image", str(image_path)])
        command.append("-")
        return command

    def _build_prompt(self, request: LlmRequest) -> str:
        lines = [
            "You are running as a non-interactive model bridge.",
            "Do not call tools, run commands, browse, inspect unrelated files, or modify files.",
            "Use only the conversation below and the explicitly attached images.",
            "Return only the final answer requested by the conversation.",
            "",
            "Conversation:",
        ]
        for message in request.messages:
            lines.append(f"[{message.role.value.upper()}]")
            lines.append(message.content)
            lines.append("")
        if request.response_format is LlmResponseFormat.JSON_OBJECT:
            lines.append("Return exactly one valid JSON object without Markdown fences.")
        elif request.response_format is LlmResponseFormat.JSON_SCHEMA:
            lines.append("Return only JSON matching the attached output schema.")
        return "\n".join(lines).rstrip() + "\n"

    def _write_images(self, request: LlmRequest, workspace: Path) -> list[Path]:
        paths: list[Path] = []
        for index, image in enumerate(request.images, start=1):
            suffix = _MEDIA_SUFFIXES[image.media_type]
            path = workspace / f"input-image-{index:02d}{suffix}"
            path.write_bytes(base64.b64decode(image.data_base64, validate=True))
            paths.append(path)
        return paths

    def _write_schema(self, request: LlmRequest, workspace: Path) -> Path | None:
        if request.response_format is not LlmResponseFormat.JSON_SCHEMA:
            return None
        if request.json_schema is None:
            raise LlmInvalidRequestError(
                "JSON Schema output requires schema metadata",
                provider=self.name.value,
                model=request.model or self.settings.model,
            )
        path = workspace / "output-schema.json"
        path.write_text(
            json.dumps(
                request.json_schema.schema_definition,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        return path

    def _raise_process_error(self, execution: CodexCliExecution, *, model: str) -> None:
        combined = "\n".join(
            part.strip() for part in (execution.stderr, execution.stdout) if part.strip()
        )
        safe_message = _SECRET_PATTERN.sub("sk-***REDACTED***", combined)[:800]
        lowered = combined.casefold()
        error_type: type[LlmError]
        if "401" in lowered or "unauthorized" in lowered or "invalid api key" in lowered:
            error_type = LlmAuthenticationError
            retryable = False
        elif "429" in lowered or "rate limit" in lowered:
            error_type = LlmRateLimitError
            retryable = True
        else:
            error_type = LlmTransportError
            retryable = any(
                marker in lowered for marker in ("timeout", "timed out", "502", "503", "504")
            )
        detail = f": {safe_message}" if safe_message else ""
        raise error_type(
            f"third-party Codex CLI request failed with exit code {execution.returncode}{detail}",
            provider=self.name.value,
            model=model,
            retryable=retryable,
        )
