# Generic third-party Codex CLI bridge

PR #17 adds an experimental provider named `third_party_codex`. The name is
intentionally generic: the project does not assume a particular gateway,
reseller, switcher, host, or brand.

## Why the Codex app works when a direct project request may fail

A switcher generally changes the user-level Codex configuration. Codex remains
the HTTP/SSE client. It reads `model_provider`, `base_url`, `wire_api`,
`env_key`, retry and stream settings, and static headers from
`~/.codex/config.toml`; it then constructs the exact Responses request and
consumes the event stream expected by that provider.

The earlier project experiment was a separately written HTTP adapter. It used a
different gateway host and attempted one non-streaming image plus strict-schema
request. A timeout in that adapter demonstrated only that its request/response
behavior was not compatible enough. It did not demonstrate that Codex itself
could not use the configured provider.

PR #17 therefore delegates transport compatibility to `codex exec` instead of
reimplementing an undocumented third-party protocol.

## Required Codex user configuration

The bridge expects an already working user-level configuration similar in shape
to the following. Values are examples only:

```toml
model_provider = "custom"
model = "your-model"

[model_providers.custom]
name = "custom"
base_url = "https://your-provider.example/codex"
wire_api = "responses"
env_key = "CODEX_API_KEY"
supports_websockets = false
http_headers = { "x-custom-header" = "provider-required-value" }
```

The project does not parse, copy, or commit this file. The gateway URL and
headers remain machine-local Codex configuration.

## Project configuration

```dotenv
CUMCM_LLM_PROFILE=third_party_codex
CUMCM_LLM_TEXT_MODEL=your-model
CUMCM_LLM_VISION_MODEL=your-model
CUMCM_LLM_CODEX_EXECUTABLE=codex
# CUMCM_LLM_CODEX_PROFILE=optional-codex-profile
CODEX_API_KEY=
```

The key may be supplied by the current process or the ignored project-root
`.env`. The bridge injects it into the child process under the configured
`api_key_env`; it never places the key on the command line or in artifacts.

## Isolation and provenance

Each request:

1. creates a temporary directory;
2. writes only the current inline images and optional JSON Schema;
3. runs `codex exec --ephemeral`;
4. forces `--sandbox read-only` and approval policy `never`;
5. disables shell, unified-exec, multi-agent, app, hook, and web-search features;
6. captures the final response through `--output-last-message`;
7. deletes the temporary directory.

Artifacts identify the provider as `third_party_codex`, set
`official_openai=false`, and record `transport=codex_exec`. A configured model
name is a third-party model claim, not proof of the upstream model identity.
Token usage is recorded as unavailable rather than inferred.

## Dry-run-first smoke test

```powershell
.\scripts\smoke_test_third_party_codex.ps1
```

The dry run sends nothing. The first online test uses only a generated public
black-square image:

```powershell
.\scripts\smoke_test_third_party_codex.ps1 -Execute
```

Only after that probe succeeds should a private page be selected, first without
`-Execute`, then with explicit execution.
## Create a local environment file

Start from the committed safe template:

    Copy-Item .env.example .env -Force

Then set `CUMCM_LLM_PROFILE=third_party_codex`, fill `CODEX_API_KEY`, and leave
the generic `CUMCM_LLM_TEXT_*` and `CUMCM_LLM_VISION_*` override lines
commented unless an override is intentional. The gateway URL, provider,
headers, and Responses wire configuration remain in the user's Codex
`config.toml`.
