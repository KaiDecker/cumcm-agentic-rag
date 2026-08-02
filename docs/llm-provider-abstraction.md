# LLM provider abstraction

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
