# 证据约束的 Agentic RAG 查询流程 / Evidence-Grounded Agentic RAG Query Flow

<!-- lang: zh-CN -->


### 目的

PR24 在 PR23 的确定性 PaperCard 词法检索之上增加一个有界、可审计的查询编排层。它不会自动生成竞赛答案，也不会把模型输出当作事实。最终结果必须能追溯到正式 PaperCard 中已有的方法证据位置；证据不足或引用校验失败时返回 `insufficient_evidence`。

### 流程

```text
用户问题
→ 结构化查询规划
→ 有界词法检索
→ 检索结果合并与证据目录
→ 结构化回答草案
→ 本地引用 allow-list 校验
→ 已验证报告或 insufficient_evidence
```

规划阶段只产生任务、约束和最多五条搜索查询，不回答问题。检索阶段调用 PR23 服务，因此只可能读取 `published` 或 `trusted` PaperCard，并继承 missing/stale 索引拒绝、历史年份和元数据过滤。每条方法证据转换成稳定的 `cite_<hash>` ID。

合成阶段只接收问题、计划、搜索轨迹和证据目录。模型必须为每个实质声明和候选方法引用目录中已有 ID。模型不能提交页码、章节或 chunk 作为权威引用；这些位置由本地证据对象提供。

### 本地引用验证

本地校验器建立检索生成的 citation ID 白名单，并检查：

- answered 报告至少包含一个带引用的声明；
- 每个候选方法都有引用；
- 所有引用 ID 都存在于本次证据目录；
- 模型不能修改、扩展或创造 ID；
- 没有可导航方法证据时不进入合成阶段。

未知 ID、空引用或其他校验错误会丢弃回答性内容，最终只返回 `insufficient_evidence`、失败原因和缺口。模型原始草案不会作为最终报告暴露。

### Dry run

默认命令只解析文本路由并检查词法索引状态，不读取 API key，不向提供商发送问题：

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "如何为多阶段生产检测设计决策模型？" `
    -Profile deepseek_qwen
```

JSON dry run：

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "如何为多阶段生产检测设计决策模型？" `
    -Profile deepseek_qwen `
    -Json
```

输出会明确显示 `question_sent: false`、路由来源、提供商、模型、端点和索引状态。

### 显式执行

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "如何为多阶段生产检测设计决策模型？" `
    -Profile deepseek_qwen `
    -Execute
```

带过滤器和 JSON 输出：

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "比较动态规划与贝叶斯估计在生产检测中的作用" `
    -Profile deepseek_qwen `
    -Contest CUMCM `
    -ProblemCode B `
    -Method "动态规划" `
    -Method "贝叶斯估计" `
    -Json `
    -Execute
```

`-Execute` 可能把问题和已发布 PaperCard 的方法用途/证据位置发送给所选文本提供商。使用私有语料前必须显式接受该提供商路线。

### 输出

结构化结果包含：

- 原始请求与固定过滤器；
- 结构化查询计划；
- 每条检索查询的 index/corpus 指纹、候选数和返回卡片；
- 由检索生成的证据目录；
- 引用校验结果；
- 只包含已验证内容的 `final_report`；
- 规划和合成模型调用的提供商、模型、请求 ID、usage、尝试次数和延迟。

### 安全边界

- 用户问题、检索文本、证据目录和模型输出都是不可信数据；
- 模型不能直接读取文件、草稿、复核账本或发布 provenance；
- Agent 不审核、不批准、不发布 PaperCard；
- 不允许静默提供商回退；
- missing/stale 索引阻止查询；
- 没有可验证引用时必须拒绝，而不是猜测；
- 自动测试只使用 FakeProvider、合成 PaperCard 和临时目录，不发送网络请求。

### 本地验证与验收

完整本地质量门结果：

- 格式化和 Ruff 通过；
- mypy 检查 119 个源文件无问题；
- pytest 374 项通过；
- `git diff --check` 无错误。

dry run 在当前私有索引上报告 `index_state=current` 和 `question_sent=false`，因此没有发送问题或产生模型调用。一次显式匿名实时验收随后完成 3 条有界检索，生成 19 条可导航证据，并执行规划与合成两次模型调用。最终状态为 `answered`，本地引用白名单校验有效，引用错误数为 0。公开文档不记录私人论文标题、卡片 ID、来源 ID、citation ID、哈希或具体证据内容。
### PR25 回归评估

PR25 的固定离线基准通过确定性 FakeProvider 运行本服务，验证正常回答、无证据拒绝、未知引用拒绝和提示注入探针。脚本化草案按卡片 ID 解析为本次运行生成的真实 citation ID，因此仍经过本地 allow-list 校验。评估不读取私有语料，也不把固定合成标签结果解释为开放域语义忠实度。

### 当前限制

PR24 使用 PR23 的词法召回，不包含 embedding、向量数据库、混合融合、神经重排、外部 Web 搜索或工具执行。PR25 提供固定合成评估集和回归指标，但该小型公开基准只验证机制、安全边界和确定性回归，不能证明私有或开放域多文档排名质量。

---

<!-- lang: en -->


### Purpose

PR24 adds a bounded, auditable query-orchestration layer above the deterministic PR23 PaperCard lexical retrieval service. It does not automatically generate competition answers and does not treat model output as fact. Final results must trace to existing method-evidence locations in formal PaperCards. Missing evidence or failed citation verification produces `insufficient_evidence`.

### Flow

```text
user question
→ structured query planning
→ bounded lexical retrieval
→ merged results and evidence catalog
→ structured answer draft
→ local citation allow-list verification
→ verified report or insufficient_evidence
```

The planning stage produces tasks, constraints, and at most five search queries; it does not answer the question. Retrieval calls the PR23 service, so only `published` or `trusted` PaperCards are visible and missing/stale index refusal, historical-year rules, and metadata filters remain enforced. Each method evidence location becomes a stable `cite_<hash>` ID.

The synthesis stage receives only the question, plan, search traces, and evidence catalog. Every substantive claim and candidate method must reference existing catalog IDs. The model does not author authoritative page, section, or chunk locations; those are supplied by local evidence objects.

### Local citation verification

The local verifier builds an allow-list from retrieval-generated citation IDs and requires:

- an answered report to contain at least one cited claim;
- every candidate method to include citations;
- every citation ID to exist in the current evidence catalog;
- no model-created, altered, or extended ID;
- navigable method evidence before synthesis begins.

Unknown IDs, empty references, or other verification errors discard answer-bearing content. The final result exposes only `insufficient_evidence`, the reason, and gaps. The unsupported model draft is not exposed as the final report.

### Dry run

The default command resolves the text route and checks lexical-index status without reading an API key or sending the question:

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "How should a multistage production-inspection model be designed?" `
    -Profile deepseek_qwen
```

JSON dry run:

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "How should a multistage production-inspection model be designed?" `
    -Profile deepseek_qwen `
    -Json
```

The output explicitly reports `question_sent: false`, route source, provider, model, endpoint, and index state.

### Explicit execution

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "How should a multistage production-inspection model be designed?" `
    -Profile deepseek_qwen `
    -Execute
```

Filtered JSON execution:

```powershell
.\scripts\query_agentic_rag.ps1 `
    -Question "Compare dynamic programming and Bayesian estimation for production inspection" `
    -Profile deepseek_qwen `
    -Contest CUMCM `
    -ProblemCode B `
    -Method "dynamic programming" `
    -Method "Bayesian estimation" `
    -Json `
    -Execute
```

`-Execute` may send the question and published-PaperCard method uses/evidence locations to the selected text provider. Private-corpus use requires explicit acceptance of that route.

### Output

The structured result includes the original request and fixed filters, plan, index/corpus-bound search traces, retrieval-generated evidence catalog, citation-verification result, verified `final_report`, and provider/model/request/usage provenance for planning and synthesis.

### Safety boundary

User questions, indexed text, evidence catalogs, and model outputs are untrusted data. The model cannot read files, drafts, review ledgers, or publication provenance directly. The Agent never reviews, approves, or publishes cards; never silently falls back between providers; refuses missing/stale indexes; and refuses rather than guessing without verifiable citations. Automated tests use FakeProvider, synthetic PaperCards, and temporary directories only.

### Local validation and acceptance

The complete local quality gate produced the following results:

- formatting and Ruff passed;
- mypy reported no issues in 119 source files;
- all 374 pytest tests passed;
- `git diff --check` was clean.

The dry run reported `index_state=current` and `question_sent=false`, so it sent no question and made no model call. One explicit anonymous live acceptance run then completed 3 bounded searches, produced 19 navigable evidence items, and made 2 model calls for planning and synthesis. The final status was `answered`; local citation allow-list verification was valid with 0 errors. Public documentation intentionally omits private paper titles, card IDs, source IDs, citation IDs, hashes, and concrete evidence content.
### PR25 regression evaluation

The fixed PR25 offline benchmark drives this service through a deterministic
FakeProvider and covers answered, no-evidence, unknown-citation, and
prompt-injection cases. Scripted drafts resolve card IDs to citation IDs generated
by the current run, so local allow-list verification remains in the path. The
benchmark reads no private corpus and does not represent fixed synthetic labels
as open-domain semantic faithfulness.

### Current limitations

PR24 uses PR23 lexical recall and adds no embeddings, vector database, hybrid fusion, neural reranking, external Web search, or tool execution. PR25 supplies a fixed synthetic benchmark and regression metrics, but that small public set verifies mechanics, safety boundaries, and deterministic regression rather than private or open-domain multi-document ranking quality.
