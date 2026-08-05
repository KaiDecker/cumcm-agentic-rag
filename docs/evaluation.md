# 评估策略 / Evaluation Strategy

<!-- lang: zh-CN -->
## 中文

### 目的

评估必须区分“系统能运行”与“检索和回答质量足够好”。PR23/PR24 的单元测试验证边界和确定性；PR25 将建立公开或合成的回归基准。

### 检索指标

至少记录 Recall@K、MRR、Hit@K、过滤准确率、历史可用性正确率、稳定排序和 stale 索引拒绝。词法系统是基线，只有评估证明存在缺口后才考虑嵌入、融合或重排。

### Agent 指标

记录引用 ID 有效率、引用位置可导航率、答案忠实度、不支持声明率、证据不足时的拒绝正确率、提示注入抵抗、规划查询数量、提供商失败行为、延迟和成本。

### 数据与隐私

CI 基准必须使用合成或可公开分发的数据。私人语料只允许记录匿名汇总，不提交问题、标题、卡片 ID、哈希或模型原文。

### 回归门槛

指标阈值应在 PR25 中随固定查询集一起版本化。质量下降、引用无效或安全拒绝回归应阻止合并；提供商在线探测不能成为 CI 必需条件。

---

<!-- lang: en -->
## English

## Purpose

Evaluation separates operational correctness from retrieval and answer quality.

## Retrieval metrics

Track Recall@K, MRR, Hit@K, filter accuracy, historical-availability accuracy, deterministic ranking, and stale-index refusal.

## Agent metrics

Track citation validity, navigability, faithfulness, unsupported-claim rate, correct evidence-insufficient refusal, prompt-injection resistance, latency, provider reliability, and cost.

## Data and privacy

CI uses synthetic or redistributable data. Private acceptance reports anonymous aggregates only.

## Regression gates

PR25 will version fixed query sets and thresholds. Safety or citation regressions must block merging; online provider probes remain optional.
