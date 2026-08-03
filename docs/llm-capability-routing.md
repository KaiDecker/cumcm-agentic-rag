# Capability-based LLM routing

PR #16 separates provider selection by capability instead of assuming that one
provider must handle every task.

## Supported profiles

| Profile | Text capability | Vision capability |
|---|---|---|
| `openai` | official OpenAI | official OpenAI |
| `deepseek_qwen` | official DeepSeek | official Qwen |
| `qwen` | official Qwen | official Qwen |
| `third_party_codex` | Codex CLI user provider | Codex CLI user provider |
| `disabled` | legacy `CUMCM_LLM_PROVIDER` fallback | legacy fallback when image-capable |

The profile selects providers only. API keys are still resolved by each
provider at construction time and are never stored in routing settings. Shared
timeout and retry settings continue to use the existing `CUMCM_LLM_*` names and
apply to both capability routes.

## Configuration

Recommended local `.env` configuration for DeepSeek plus Qwen:

```dotenv
CUMCM_LLM_PROFILE=deepseek_qwen

CUMCM_LLM_TEXT_MODEL=deepseek-v4-flash
CUMCM_LLM_TEXT_BASE_URL=https://api.deepseek.com
CUMCM_LLM_TEXT_API_KEY_ENV=DEEPSEEK_API_KEY
CUMCM_LLM_TEXT_MAX_OUTPUT_TOKENS=1024

CUMCM_LLM_VISION_MODEL=qwen3.7-flash
CUMCM_LLM_VISION_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
CUMCM_LLM_VISION_API_KEY_ENV=DASHSCOPE_API_KEY
CUMCM_LLM_VISION_MAX_OUTPUT_TOKENS=8192

DEEPSEEK_API_KEY=
DASHSCOPE_API_KEY=
```

Qwen-only:

```dotenv
CUMCM_LLM_PROFILE=qwen
CUMCM_LLM_TEXT_MODEL=qwen3.7-flash
CUMCM_LLM_VISION_MODEL=qwen3.7-flash
```

Official OpenAI:

```dotenv
CUMCM_LLM_PROFILE=openai
CUMCM_LLM_TEXT_MODEL=gpt-5.6-luna
CUMCM_LLM_VISION_MODEL=gpt-5.6-luna
OPENAI_API_KEY=
```

## Precedence

Provider selection follows this order:

1. an explicit visual command `-Provider` override;
2. `CUMCM_LLM_PROFILE`;
3. the legacy `CUMCM_LLM_PROVIDER` configuration when the profile is disabled.

Model, base URL, key-variable name, and output-token limit can be overridden
independently for text and vision. Capability overrides do not leak into the
other route.

## Inspect routes safely

```powershell
.\scripts\show_llm_routes.ps1 -Profile deepseek_qwen
```

The command prints providers, models, endpoints, key environment-variable
names, and output limits. It does not read key values and does not send a
request.

## Visual enhancement

Use the configured vision route:

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Profile deepseek_qwen `
  -PrivateRoot "data/private" `
  -MaxPages 1
```

The command remains a dry run unless `-Execute` is supplied. A one-run explicit
override remains available:

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Provider qwen `
  -PrivateRoot "data/private" `
  -MaxPages 1
```

`-Profile` and `-Provider` are mutually exclusive.

## Compatibility

Existing local configurations using only `CUMCM_LLM_PROVIDER` continue to work
while `CUMCM_LLM_PROFILE=disabled`. A legacy DeepSeek provider can satisfy text
routing but is rejected for vision routing before any API key is resolved.

This PR does not add fallback retries between providers. The optional
`third_party_codex` route is implemented as a separate Codex CLI transport,
not as an HTTP provider pretending to be official OpenAI.

## Third-party Codex CLI profile

The generic bridge delegates protocol compatibility to the installed Codex CLI:

```dotenv
CUMCM_LLM_PROFILE=third_party_codex
CUMCM_LLM_TEXT_MODEL=gpt-5.6-sol
CUMCM_LLM_VISION_MODEL=gpt-5.6-sol
CUMCM_LLM_CODEX_EXECUTABLE=codex
CODEX_API_KEY=
```

The project does not store a gateway URL. Codex reads its user-level
`~/.codex/config.toml`, including `model_provider`, `base_url`, `wire_api`,
`env_key`, and custom headers. Consequently this profile can work with any
compatible third-party provider selected by the user's Codex configuration.

The route launches `codex exec` in a temporary directory containing only the
current request images and JSON Schema. Each run forces an ephemeral session, a
read-only sandbox, no approvals, and disables shell, unified-exec, and
multi-agent tools. Provider/model identity is recorded as third-party claimed
provenance rather than official OpenAI provenance.
## Profile switching and capability overrides

`CUMCM_LLM_TEXT_*` and `CUMCM_LLM_VISION_*` are explicit global overrides.
They apply after the selected profile is resolved. When switching profiles,
comment out or update old overrides unless carrying them forward is deliberate.

For example, a copied DeepSeek plus Qwen configuration can otherwise make the
`third_party_codex` profile display DeepSeek/Qwen model names and key-variable
names even though transport is delegated to `codex exec`.
