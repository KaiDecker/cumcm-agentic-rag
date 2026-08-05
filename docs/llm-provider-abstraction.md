# LLM 提供商抽象 / LLM Provider Abstraction

<!-- lang: zh-CN -->
## 中文

### 实现范围

提供商抽象定义统一的文本/图像请求、响应、usage、能力声明和 `LlmProvider` 协议，提供 FakeProvider、结构化 JSON 本地 Pydantic 校验、DeepSeek 适配器、类型化错误、有限重试与标准化请求元数据。隐藏推理字段不持久化，只保留最终内容和可审计 usage。

### 能力与安全默认值

提供商必须显式声明文本、图像、JSON object/schema、工具和 reasoning 能力。结构化输出先使用最强声明模式，再在本地验证；不匹配即失败。默认 LLM 为 disabled，设置只保存密钥环境变量名，不保存密钥；不得提交 `.env`。

### 本地配置、dry run 与重试

DeepSeek 等可通过进程环境或未跟踪 `.env` 配置。smoke test 默认只显示提供商、模型、端点和 token 上限，显式执行才发送请求。只重试传输错误、429 和 5xx，并受最大次数/退避上限约束；认证、余额、无效请求和 schema 错误不重试。

### 扩展

新提供商必须实现同一协议并声明能力。视觉、路由和第三方 Codex 在独立文档中定义，不能通过伪装成其他官方提供商来复用接口。

### 命令与配置示例

以下代码块保持机器可执行形式，不翻译标识符：

```dotenv
CUMCM_LLM_PROVIDER=disabled
```

```dotenv
CUMCM_LLM_API_KEY_ENV=DEEPSEEK_API_KEY
```

```powershell
$env:CUMCM_LLM_PROVIDER = "deepseek"
$env:CUMCM_LLM_MODEL = "deepseek-v4-flash"
$env:CUMCM_LLM_BASE_URL = "https://api.deepseek.com"
$env:DEEPSEEK_API_KEY = "your-local-secret"
```

```powershell
.\scripts\smoke_test_deepseek.ps1
```

```powershell
.\scripts\smoke_test_deepseek.ps1 `
  -Prompt "用一句话说明检索增强生成。" `
  -MaxOutputTokens 128 `
  -Execute
```

```powershell
.\scripts\smoke_test_deepseek.ps1 `
  -Prompt 'Return JSON with keys "status" and "message".' `
  -Json `
  -MaxOutputTokens 128 `
  -Execute
```

```dotenv
CUMCM_LLM_MAX_ATTEMPTS=3
CUMCM_LLM_INITIAL_RETRY_DELAY_SECONDS=0.5
CUMCM_LLM_RETRY_MULTIPLIER=2.0
CUMCM_LLM_MAX_RETRY_DELAY_SECONDS=8.0
```

---

<!-- lang: en -->
## English

PR #14 introduces a provider-neutral synchronous text-generation boundary.
It deliberately does not render PDF pages, send images, call OpenAI, or consume
the private visual-review queue.

## Implemented scope

The public abstraction includes:

- validated text messages, requests, responses, usage, and model capabilities;
- an `LlmProvider` protocol used by later card and agent services;
- deterministic `FakeProvider` responses for tests and offline workflows;
- client-side Pydantic validation for JSON-object responses;
- a DeepSeek Chat Completions adapter;
- typed authentication, balance, request, rate-limit, server, transport, and
  response failures;
- bounded retry for transport failures, HTTP 429, and HTTP 5xx responses;
- `Retry-After` handling with a configured upper bound;
- normalized request IDs, provider request IDs, model IDs, latency, attempts,
  finish reasons, and token usage;
- an explicit dry-run-first DeepSeek smoke-test command.

The adapter intentionally does not persist or expose provider reasoning fields.
Only final assistant content and auditable usage metadata enter the normalized
response. The adapter explicitly requests non-thinking mode so that this initial
text foundation has predictable behavior and does not retain hidden reasoning
content.

## Capability boundary

The current DeepSeek adapter declares:

| Capability | Supported |
|---|---:|
| Text input | Yes |
| Image input | No |
| JSON-object output | Yes |
| Strict server-side JSON Schema | No |
| Tool calling through this abstraction | No |
| Exposed reasoning controls or reasoning text | No |

Structured output uses provider JSON-object mode and then validates the returned
object locally with a Pydantic model. A schema mismatch is a typed failure; it is
never silently accepted.

## Safe defaults

LLM use is disabled unless explicitly configured:

```dotenv
CUMCM_LLM_PROVIDER=disabled
```

No API key is stored in `LlmSettings`. The configuration stores only the name of
the environment variable that contains the secret. The default is:

```dotenv
CUMCM_LLM_API_KEY_ENV=DEEPSEEK_API_KEY
```

Never commit `.env` or a real API key.

## Local DeepSeek configuration

PowerShell session example:

```powershell
$env:CUMCM_LLM_PROVIDER = "deepseek"
$env:CUMCM_LLM_MODEL = "deepseek-v4-flash"
$env:CUMCM_LLM_BASE_URL = "https://api.deepseek.com"
$env:DEEPSEEK_API_KEY = "your-local-secret"
```

The model ID must be checked against the account's current `/models` response.
The legacy `deepseek-chat` and `deepseek-reasoner` aliases are not used by this
project.

## Dry run and explicit execution

The wrapper performs a dry run by default:

```powershell
.\scripts\smoke_test_deepseek.ps1
```

It prints the selected provider, model, endpoint, and maximum output tokens but
does not send a request.

One explicit billable text request:

```powershell
.\scripts\smoke_test_deepseek.ps1 `
  -Prompt "用一句话说明检索增强生成。" `
  -MaxOutputTokens 128 `
  -Execute
```

One explicit JSON-object request:

```powershell
.\scripts\smoke_test_deepseek.ps1 `
  -Prompt 'Return JSON with keys "status" and "message".' `
  -Json `
  -MaxOutputTokens 128 `
  -Execute
```

The wrapper never prints the API key. It does print normalized token usage and
provider request metadata after a successful request.

## Retry behavior

The adapter retries only failures that may succeed without changing the
request:

- transport failures;
- HTTP 429 rate limits;
- HTTP 5xx provider failures.

It does not retry:

- HTTP 400 or 422 invalid requests;
- HTTP 401 authentication failures;
- HTTP 402 insufficient balance;
- malformed or schema-invalid successful responses.

Default retry settings are intentionally bounded:

```dotenv
CUMCM_LLM_MAX_ATTEMPTS=3
CUMCM_LLM_INITIAL_RETRY_DELAY_SECONDS=0.5
CUMCM_LLM_RETRY_MULTIPLIER=2.0
CUMCM_LLM_MAX_RETRY_DELAY_SECONDS=8.0
```

## Future providers

Later providers must implement the same `LlmProvider` protocol and declare
capabilities explicitly. OpenAI multimodal support belongs in a separate PR
because it adds image inputs, page rendering, cost controls, and private visual
enhancement artifacts.

OpenCode Zen and Go are intentionally outside the current scope.
