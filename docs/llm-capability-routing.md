# 基于能力的 LLM 路由 / Capability-Based LLM Routing

<!-- lang: zh-CN -->
## 中文

### 支持的 profile

`openai` 使用 OpenAI 文本+视觉；`deepseek_qwen` 使用 DeepSeek 文本+Qwen 视觉；`qwen` 两者均用 Qwen；`third_party_codex` 委托用户 Codex CLI；`disabled` 仅在显式兼容旧配置时解析。profile 只选择提供商，密钥在构建适配器时解析。

### 配置与优先级

`CUMCM_LLM_TEXT_*` 和 `VISION_*` 可分别覆盖模型、base URL、密钥变量名和 token。选择优先级是命令显式 provider、profile、最后是 profile disabled 时的旧 provider。切换 profile 时应清理旧覆盖，避免显示错误模型或密钥变量。

### 安全检查与视觉增强

`show_llm_routes.ps1` 只打印提供商、模型、端点和密钥变量名，不读取密钥、不请求网络。视觉命令默认 dry run；`-Profile` 与 `-Provider` 互斥。DeepSeek 文本路由不能满足视觉能力。

### 第三方 Codex

该 profile 启动 `codex exec`，配置来自用户 `~/.codex/config.toml`。项目不存网关 URL；每次请求在临时隔离目录、只读 sandbox、无批准和受限工具下运行。来源必须记录为第三方声明，不是官方 OpenAI。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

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

```dotenv
CUMCM_LLM_PROFILE=qwen
CUMCM_LLM_TEXT_MODEL=qwen3.7-flash
CUMCM_LLM_VISION_MODEL=qwen3.7-flash
```

```dotenv
CUMCM_LLM_PROFILE=openai
CUMCM_LLM_TEXT_MODEL=gpt-5.6-luna
CUMCM_LLM_VISION_MODEL=gpt-5.6-luna
OPENAI_API_KEY=
```

```powershell
.\scripts\show_llm_routes.ps1 -Profile deepseek_qwen
```

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Profile deepseek_qwen `
  -PrivateRoot "data/private" `
  -MaxPages 1
```

```powershell
.\scripts\enhance_visual_review_pages.ps1 `
  -Provider qwen `
  -PrivateRoot "data/private" `
  -MaxPages 1
```

```dotenv
CUMCM_LLM_PROFILE=third_party_codex
CUMCM_LLM_TEXT_MODEL=gpt-5.6-sol
CUMCM_LLM_VISION_MODEL=gpt-5.6-sol
CUMCM_LLM_CODEX_EXECUTABLE=codex
CODEX_API_KEY=
```

---

<!-- lang: en -->
## English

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
