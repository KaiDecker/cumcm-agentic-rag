"""Tests for the generic third-party Codex CLI bridge."""

from __future__ import annotations

import base64
import json
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from cumcm_agent.llm.config import LlmSettings
from cumcm_agent.llm.exceptions import (
    LlmAuthenticationError,
    LlmConfigurationError,
    LlmInvalidRequestError,
    LlmResponseError,
    LlmTransportError,
)
from cumcm_agent.llm.factory import build_llm_provider
from cumcm_agent.llm.schemas import (
    LlmImageInput,
    LlmJsonSchema,
    LlmMessage,
    LlmMessageRole,
    LlmRequest,
    LlmResponseFormat,
)
from cumcm_agent.llm.third_party_codex import (
    CodexCliExecution,
    ThirdPartyCodexProvider,
)


class FakeRunner:
    def __init__(
        self,
        *,
        output_text: str = '{"ok":true}',
        execution: CodexCliExecution | None = None,
        exception: Exception | None = None,
    ) -> None:
        self.output_text = output_text
        self.execution = execution or CodexCliExecution(0, "", "")
        self.exception = exception
        self.calls: list[dict[str, object]] = []

    def run(
        self,
        command: Sequence[str],
        *,
        cwd: Path,
        input_text: str,
        env: Mapping[str, str],
        timeout_seconds: float,
    ) -> CodexCliExecution:
        command_list = list(command)
        output_path = Path(command_list[command_list.index("--output-last-message") + 1])
        schema_payload = None
        if "--output-schema" in command_list:
            schema_path = Path(command_list[command_list.index("--output-schema") + 1])
            schema_payload = json.loads(schema_path.read_text(encoding="utf-8"))
        image_payloads = [
            Path(command_list[index + 1]).read_bytes()
            for index, item in enumerate(command_list)
            if item == "--image"
        ]
        self.calls.append(
            {
                "command": command_list,
                "cwd": cwd,
                "input_text": input_text,
                "env": dict(env),
                "timeout_seconds": timeout_seconds,
                "schema": schema_payload,
                "images": image_payloads,
            }
        )
        if self.exception is not None:
            raise self.exception
        if self.execution.returncode == 0:
            output_path.write_text(self.output_text, encoding="utf-8")
        return self.execution

    def version(
        self,
        executable: str,
        *,
        env: Mapping[str, str],
        timeout_seconds: float,
    ) -> str | None:
        return "codex-cli 1.2.3"


def settings(**overrides: object) -> LlmSettings:
    return LlmSettings.third_party_codex_defaults(
        timeout_seconds=30,
        **overrides,
    )


def request(*, temperature: float | None = None) -> LlmRequest:
    return LlmRequest(
        messages=[
            LlmMessage(
                role=LlmMessageRole.USER,
                content="Inspect the synthetic image and return JSON.",
            )
        ],
        images=[
            LlmImageInput(
                media_type="image/png",
                data_base64=base64.b64encode(b"synthetic-png").decode("ascii"),
            )
        ],
        response_format=LlmResponseFormat.JSON_SCHEMA,
        json_schema=LlmJsonSchema(
            name="probe",
            schema_definition={
                "type": "object",
                "properties": {"ok": {"type": "boolean"}},
                "required": ["ok"],
                "additionalProperties": False,
            },
        ),
        temperature=temperature,
        max_output_tokens=256,
    )


def provider(
    monkeypatch: pytest.MonkeyPatch,
    runner: FakeRunner,
    **overrides: object,
) -> ThirdPartyCodexProvider:
    monkeypatch.setenv("CODEX_API_KEY", "test-secret")
    return ThirdPartyCodexProvider(
        settings(**overrides),
        runner=runner,
        executable_resolver=lambda _: "C:/tools/codex.exe",
        clock=iter([10.0, 10.25]).__next__,
    )


def test_defaults_are_generic_and_do_not_claim_official_openai() -> None:
    resolved = settings()

    assert resolved.provider == "third_party_codex"
    assert resolved.model == "gpt-5.6-sol"
    assert resolved.api_key_env == "CODEX_API_KEY"
    assert resolved.codex_executable == "codex"


def test_bridge_builds_isolated_codex_exec_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runner = FakeRunner()
    result = provider(
        monkeypatch,
        runner,
        codex_profile="gateway-profile",
    ).generate(request())

    call = runner.calls[0]
    command = call["command"]
    assert isinstance(command, list)
    assert command[:4] == [
        "C:/tools/codex.exe",
        "--ask-for-approval",
        "never",
        "exec",
    ]
    assert "--ephemeral" in command
    assert command[command.index("--sandbox") + 1] == "read-only"
    assert command[command.index("--profile") + 1] == "gateway-profile"
    assert "features.shell_tool=false" in command
    assert "features.unified_exec=false" in command
    assert "features.multi_agent=false" in command
    assert "features.apps=false" in command
    assert "features.hooks=false" in command
    assert 'web_search="disabled"' in command
    assert call["images"] == [b"synthetic-png"]
    assert call["schema"] == request().json_schema.schema_definition
    child_env = call["env"]
    assert isinstance(child_env, dict)
    assert child_env["CODEX_API_KEY"] == "test-secret"
    assert "test-secret" not in " ".join(command)
    assert result.provider.value == "third_party_codex"
    assert result.text == '{"ok":true}'
    assert result.latency_ms == 250
    assert result.metadata["official_openai"] is False
    assert result.metadata["token_usage_available"] is False
    assert result.metadata["web_search"] == "disabled"


def test_factory_builds_third_party_codex_provider() -> None:
    result = build_llm_provider(settings())

    assert isinstance(result, ThirdPartyCodexProvider)
    assert result.capabilities.image_input is True
    assert result.capabilities.json_schema_output is True


def test_missing_executable_fails_before_starting_process(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CODEX_API_KEY", "test-secret")
    instance = ThirdPartyCodexProvider(
        settings(),
        runner=FakeRunner(),
        executable_resolver=lambda _: None,
    )

    with pytest.raises(LlmConfigurationError, match="not found"):
        instance.generate(request())


def test_missing_key_fails_without_leaking_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing_key_env = "CUMCM_TEST_MISSING_CODEX_API_KEY"
    monkeypatch.delenv(missing_key_env, raising=False)
    instance = ThirdPartyCodexProvider(
        settings(api_key_env=missing_key_env),
        runner=FakeRunner(),
        executable_resolver=lambda _: "codex",
    )

    with pytest.raises(LlmConfigurationError, match=missing_key_env):
        instance.generate(request())


def test_temperature_is_rejected_explicitly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(LlmInvalidRequestError, match="temperature"):
        provider(monkeypatch, FakeRunner()).generate(request(temperature=0.2))


def test_process_timeout_is_typed_and_retryable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    timeout = subprocess.TimeoutExpired(cmd=["codex"], timeout=30)

    with pytest.raises(LlmTransportError) as captured:
        provider(monkeypatch, FakeRunner(exception=timeout)).generate(request())

    assert captured.value.retryable is True


def test_authentication_failure_is_redacted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execution = CodexCliExecution(
        1,
        "",
        "401 invalid API key sk-super-secret-value",
    )

    with pytest.raises(LlmAuthenticationError) as captured:
        provider(monkeypatch, FakeRunner(execution=execution)).generate(request())

    assert "super-secret" not in str(captured.value)
    assert "REDACTED" in str(captured.value)


def test_empty_final_message_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(LlmResponseError, match="empty"):
        provider(monkeypatch, FakeRunner(output_text="   ")).generate(request())
