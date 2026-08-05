# 通用第三方 Codex CLI 桥接 / Generic Third-Party Codex CLI Bridge

<!-- lang: zh-CN -->
## 中文

### 背景

Codex 应用能工作而直接 HTTP 请求失败，通常因为 Codex CLI 已在用户配置中处理自定义 `model_provider`、`base_url`、wire API、密钥环境变量和 headers。项目因此复用已验证的 CLI 协议，而不是猜测网关兼容性。

### 用户与项目配置

用户在 `~/.codex/config.toml` 配置提供商；项目只选择 `third_party_codex` profile、模型、可执行文件和可选 Codex profile。密钥留在环境变量或用户配置，不进入仓库。

### 隔离与来源

桥接在临时目录运行 `codex exec`，只放当前请求的图片/schema，强制临时会话、只读 sandbox、无批准并禁用 shell/unified-exec/多代理工具。输出记录为第三方来源。

### Dry run 与本地环境文件

smoke test 默认显示路由和命令，不执行。显式执行前可创建未跟踪 `.env`，但不得提交。失败应原样报告，不静默切换到官方 OpenAI 或其他提供商。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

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

```dotenv
CUMCM_LLM_PROFILE=third_party_codex
CUMCM_LLM_TEXT_MODEL=your-model
CUMCM_LLM_VISION_MODEL=your-model
CUMCM_LLM_CODEX_EXECUTABLE=codex
# CUMCM_LLM_CODEX_PROFILE=optional-codex-profile
CODEX_API_KEY=
```

```powershell
.\scripts\smoke_test_third_party_codex.ps1
```

```powershell
.\scripts\smoke_test_third_party_codex.ps1 -Execute
```

---

<!-- lang: en -->
## English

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
