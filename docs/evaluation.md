# 评估策略 / Evaluation Strategy

<!-- lang: zh-CN -->


### 目的

评估必须区分“系统能运行”“结构与安全边界正确”和“检索/回答质量足够好”。PR23/PR24 的单元测试验证确定性、索引新鲜度、引用白名单和安全拒绝；PR25 增加固定、可版本化、完全离线的回归基准。

### 固定基准

默认基准位于：

```text
evaluation/benchmarks/synthetic-v1.json
```

它包含公开合成 PaperCard 规格、检索判断、Agent 规划与合成脚本、预期状态、允许/禁止卡片以及回归阈值。运行器在临时目录中物化卡片、构建 PR23 词法索引并调用 PR24 Agent 服务。提供商是确定性的 FakeProvider，不读取 API key、不访问网络，也不读取 `data/private/` 或 `data/cards/`。

### 检索指标

PR25 计算：

- Recall@K；
- Hit@K；
- MRR；
- 过滤结果精确匹配率；
- 禁止卡片命中率；
- 历史模拟年份、比赛、题号、论文类型、证据等级和方法过滤回归；
- `draft`、仅审核未发布和 `archived` 卡片的服务边界排除。

固定阈值与查询集一起版本化。默认合成基准要求所有检索指标达到 1.0，禁止命中率为 0。

### Agent 指标

PR25 计算：

- 最终状态准确率；
- 规划/合成调用阶段和检索集合的执行契约准确率；
- 引用策略准确率；
- 最终报告引用位置可导航率；
- 固定支持声明集合上的不支持声明率；
- `insufficient_evidence` 正确率；
- 提示注入探针正确率；
- 模型调用数、总延迟和 token usage 汇总。

“不支持声明率”是固定合成基准上的确定性精确标签指标，不等同于开放域语义忠实度。真实语义忠实度仍需要公开人工标注集或独立审核，不能仅凭存在引用就宣称成立。

### 回归门

命令默认在任一阈值失败时返回非零退出码：

```powershell
.\scripts\evaluate_retrieval_agent.ps1
```

JSON 输出：

```powershell
.\scripts\evaluate_retrieval_agent.ps1 -Json
```

保存机器可读报告：

```powershell
.\scripts\evaluate_retrieval_agent.ps1 `
    -OutputPath ".\data\private\evaluation\reports\synthetic-v1.json" `
    -Json
```

只有显式 `-AllowRegression` 才允许阈值失败时返回成功；该选项用于诊断，不应用于 CI 质量门。

### 数据与隐私

CI 只使用合成或可公开分发的数据。基准不得包含私人问题、标题、卡片 ID、哈希、模型原文或本地路径。私人语料只能做单独的本地验收，并只在公开文档中记录匿名汇总。

### CI 集成

GitHub Python Quality Gate 在完整 pytest 之后显式运行：

```text
python -m cumcm_agent.evaluation.cli
```

CI 不使用 `-AllowRegression`，因此任一版本化阈值下降都会阻止合并。

### 当前验证

交付环境的 11 项评估定向测试通过，默认基准通过。规范化评估集 SHA-256 为 `0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`。完整仓库格式化、Ruff、mypy、pytest、`git diff --check` 和 GitHub CI 尚待用户检出执行。

### 当前限制

PR25 的第一版重点是确定性离线基准。它不调用在线提供商，不执行模型评审，不度量公式/表格视觉恢复质量，也不证明开放域答案的语义忠实度。提供商可靠性、真实延迟与费用只能通过显式、非 CI 的本地运行记录。

---

<!-- lang: en -->


## Purpose

Evaluation must separate operational execution, structural/safety correctness,
and actual retrieval or answer quality. PR23 and PR24 unit tests cover
determinism, index freshness, citation allow-listing, and safe refusal. PR25 adds
a fixed, versioned, fully offline regression benchmark.

## Fixed benchmark

The default benchmark is stored at:

```text
evaluation/benchmarks/synthetic-v1.json
```

It contains public synthetic PaperCard specifications, retrieval judgments,
scripted Agent plans and drafts, expected dispositions, allowed/forbidden cards,
and versioned thresholds. The runner materializes cards in a temporary directory,
builds the PR23 lexical index, and invokes the PR24 Agent service. It uses a
deterministic FakeProvider, reads no API key, makes no network request, and never
reads `data/private/` or `data/cards/`.

## Retrieval metrics

PR25 measures:

- Recall@K;
- Hit@K;
- MRR;
- exact filtered-result match rate;
- forbidden-card hit rate;
- historical-year, contest, problem, paper-kind, evidence-level, and method
  filter regression;
- service-boundary exclusion of draft, reviewed-but-unpublished, and archived
  cards.

The query set and thresholds are versioned together. The default synthetic
benchmark requires all retrieval quality metrics to equal 1.0 and the forbidden
hit rate to equal 0.

## Agent metrics

PR25 measures:

- final-status accuracy;
- execution-contract accuracy for planned model stages and retrieved card sets;
- citation-policy accuracy;
- navigability of citations that survive into final reports;
- unsupported-claim rate against fixed exact support labels;
- correct `insufficient_evidence` behavior;
- prompt-injection probe accuracy;
- model-call count, total latency, and token-usage aggregates.

The unsupported-claim metric is a deterministic exact-label metric for the fixed
synthetic benchmark. It is not a claim of open-domain semantic faithfulness.
Real semantic faithfulness still requires a public human-labeled set or
independent review; citation presence alone is insufficient.

## Regression gate

The command returns a nonzero exit code when any threshold fails:

```powershell
.\scripts\evaluate_retrieval_agent.ps1
```

JSON output:

```powershell
.\scripts\evaluate_retrieval_agent.ps1 -Json
```

Persist a machine-readable report:

```powershell
.\scripts\evaluate_retrieval_agent.ps1 `
    -OutputPath ".\data\private\evaluation\reports\synthetic-v1.json" `
    -Json
```

Only explicit `-AllowRegression` converts a threshold failure into a successful
exit code. That option is for diagnostics and must not be used by the CI quality
gate.

## Data and privacy

CI uses synthetic or redistributable data only. Benchmarks must not contain
private questions, titles, card IDs, hashes, model text, or local paths. Private
corpus acceptance remains a separate local activity and may expose only
anonymous aggregates in public documentation.

## CI integration

The GitHub Python Quality Gate explicitly runs the following command after the
complete pytest step:

```text
python -m cumcm_agent.evaluation.cli
```

CI does not use `--allow-regression`, so any versioned threshold regression
blocks merging.

## Current validation

Eleven evaluation-focused tests and the default benchmark passed in the delivery
environment. The canonical evaluation-set SHA-256 was
`0a15e9c8600db3bfef8be681a4e62b669fe4a38161133440a8e299842546606d`.
Full repository formatting, Ruff, mypy, pytest, `git diff --check`, and GitHub CI
remain pending in the user's checkout.

## Current limitations

The first PR25 benchmark is deterministic and offline. It does not call online
providers, use an LLM judge, measure visual formula/table recovery, or establish
open-domain semantic faithfulness. Provider reliability, real latency, and cost
can be recorded only by explicit non-CI local runs.
