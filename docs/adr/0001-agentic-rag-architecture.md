# ADR 0001：Agentic RAG 架构 / Agentic RAG Architecture

<!-- lang: zh-CN -->
## 中文

### 状态

已接受。该决策记录定义项目从确定性证据流水线到 Agentic RAG 应用层的基本架构。

### 背景

数学建模研究需要复用论文方法，但不能允许模型把摘要、未来论文或未经复核草稿当成事实。系统还必须支持历史模拟、私人语料、本地 Windows 工作流和多提供商路由。

### 决策

采用分层架构：原始源 → 派生证据 → 人工复核证据 → 正式 PaperCard → 私有确定性检索 → 有界 Agent。原始 PDF 是公式、表格、图和代码的最高权威。正式发布和检索都使用精确指纹；模型输出保持候选状态。

Agent 查询分为结构化规划与结构化合成，中间检索由本地 PR23 服务执行。检索结果转换成不可由模型扩展的 citation allow-list。最终回答必须通过本地校验；证据不足或引用无效时返回 `insufficient_evidence`。

### 后果

优点是可审计、可离线测试、可以比较词法与未来语义检索、且私有边界清晰。代价是流程更严格、回答可能拒绝、需要持续维护 PaperCard 与证据锚点。任何未来工具调用、向量检索或自动批准都必须通过独立 ADR/PR 扩展信任边界。

---

<!-- lang: en -->
## English

## Status

Accepted.

## Context

The project needs an auditable path from private source evidence to model-assisted decisions without allowing drafts or unsupported model claims to become facts.

## Decision

Use layered source, derived-evidence, reviewed-evidence, knowledge, retrieval, and application boundaries. Agent queries use structured planning, deterministic retrieval, an evidence allow-list, structured synthesis, and local citation verification. Invalid or insufficient evidence produces `insufficient_evidence`.

## Consequences

The system is more auditable and testable but may refuse questions and requires maintained citations. Future tool calling, semantic retrieval, or automatic approval must extend the trust boundary explicitly.
