# 文档索引 / Documentation Index

<!-- lang: zh-CN -->


### 当前状态

`PROJECT_HANDOFF.md` 记录当前 main、活动 PR、私有边界和验证状态；`roadmap.md` 记录已完成、当前、计划和延后事项；`CHANGELOG.md` 提供简要变化；`project-history.md` 记录初始化以来的真实历史；`AGENTS.md` 规定长期协作和中文优先双语规则。

### 架构与安全

阅读 `architecture.md`、`security.md`、`evaluation.md`、`retrieval-agent-evaluation.md` 和 ADR。

### PaperCard 生命周期与检索

阅读卡片 schema、JSON 仓库、分段感知草稿、人工复核发布、词法检索、PR24 的 `agentic-rag-query-flow.md`，以及 PR25 的 `retrieval-agent-evaluation.md`。

### 摄取与证据

文档注册、PDF 提取、摄取、语料审计、结构分段、清单、视觉队列、人工裁决、页面晋升和感知晋升结果的分段文档描述完整证据路径。

### LLM 基础设施

提供商抽象、OpenAI/Qwen 视觉增强、能力路由和第三方 Codex 桥接文档解释模型调用边界。所有文件先给中文主版本，再给英文完整版本。

---

<!-- lang: en -->


Start here when joining or resuming the project.

## Current state

- [`PROJECT_HANDOFF.md`](PROJECT_HANDOFF.md): current main baseline, active PR,
  private-data boundary, validation status, and next milestone.
- [`roadmap.md`](roadmap.md): completed, current, planned, deferred, and
  superseded work.
- [`../CHANGELOG.md`](../CHANGELOG.md): concise PR-by-PR changes.
- [`project-history.md`](project-history.md): reconstructed history from project
  initialization and PR1 onward.
- [`../AGENTS.md`](../AGENTS.md): durable collaboration and delivery rules for
  coding agents.

## Architecture and safety

- [`architecture.md`](architecture.md)
- [`security.md`](security.md)
- [`evaluation.md`](evaluation.md)
- [`retrieval-agent-evaluation.md`](retrieval-agent-evaluation.md)

## PaperCard lifecycle

- [`card-schema.md`](card-schema.md)
- [`card-repository.md`](card-repository.md)
- [`segmentation-aware-card-drafts.md`](segmentation-aware-card-drafts.md)
- [`paper-card-review-publication.md`](paper-card-review-publication.md)
- [`paper-card-lexical-retrieval.md`](paper-card-lexical-retrieval.md)
- [`agentic-rag-query-flow.md`](agentic-rag-query-flow.md)

## Ingestion and evidence

- [`document-registry.md`](document-registry.md)
- [`pdf-extraction.md`](pdf-extraction.md)
- [`pdf-ingestion-pipeline.md`](pdf-ingestion-pipeline.md)
- [`pdf-corpus-audit.md`](pdf-corpus-audit.md)
- [`paper-segmentation.md`](paper-segmentation.md)
- [`pdf-manifest-workflow.md`](pdf-manifest-workflow.md)
- [`visual-review-queue.md`](visual-review-queue.md)
- [`visual-review-adjudication.md`](visual-review-adjudication.md)
- [`approved-visual-promotion.md`](approved-visual-promotion.md)
- [`promotion-aware-segmentation.md`](promotion-aware-segmentation.md)

## LLM infrastructure

- [`llm-provider-abstraction.md`](llm-provider-abstraction.md)
- [`openai-visual-enhancement.md`](openai-visual-enhancement.md)
- [`qwen-visual-enhancement.md`](qwen-visual-enhancement.md)
- [`llm-capability-routing.md`](llm-capability-routing.md)
- [`third-party-codex-bridge.md`](third-party-codex-bridge.md)
