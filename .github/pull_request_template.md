# 拉取请求模板 / Pull Request Template

<!-- lang: zh-CN -->
## 中文

### 摘要

说明用户可见变化、实现范围和架构影响。

### 信任与私有数据边界

- [ ] 未包含私有 PDF 内容、私人标识、精确哈希、评审备注、密钥或被 Git 忽略的运行时产物。
- [ ] 自动测试只使用合成夹具和临时目录。
- [ ] 新的模型派生产物在满足文档化信任边界之前仍被视为候选。
- [ ] 用户输入、检索文本和模型输出均作为不可信数据处理。

### 文档

- [ ] 已新增或更新功能专属文档。
- [ ] 所有面向人的 Markdown 文档保持中文优先、英文完整对应。
- [ ] README 中的命令和链接已按需更新。
- [ ] `docs/PROJECT_HANDOFF.md` 反映真实当前状态和下一个 PR。
- [ ] `docs/roadmap.md` 反映已完成、当前、计划、延期和被取代的工作。
- [ ] `CHANGELOG.md` 已更新。
- [ ] 信任边界变化时已同步更新架构和安全文档。
- [ ] 文档中的命令已与真实脚本和 CLI 名称核对。

### 验证

- [ ] `./scripts/format.ps1`
- [ ] `./scripts/lint.ps1`
- [ ] `./scripts/test.ps1`
- [ ] `git diff --check`
- [ ] CI 已通过。
- [ ] 已记录准确验证数量，未虚构历史数值。

### 手工验收

只记录匿名汇总结果。私有文档 ID、内容、哈希、提供商密钥和评审备注应保留在被忽略的本地记录中。

---

<!-- lang: en -->
## English

### Summary

Describe the user-visible change, implementation scope, and architectural impact.

### Trust and private-data boundary

- [ ] No private PDF content, identifiers, exact hashes, review notes, keys, or ignored runtime artifacts are included.
- [ ] Automated tests use synthetic fixtures and temporary directories only.
- [ ] New model-derived artifacts remain candidates until the documented trust boundary is satisfied.
- [ ] User input, retrieved text, and model output are treated as untrusted data.

### Documentation

- [ ] Feature-specific documentation was added or updated.
- [ ] Every human-facing Markdown file remains complete, Chinese-first bilingual content.
- [ ] README commands and links were updated where applicable.
- [ ] `docs/PROJECT_HANDOFF.md` reflects the real current state and next PR.
- [ ] `docs/roadmap.md` reflects completed, current, planned, deferred, and superseded work.
- [ ] `CHANGELOG.md` was updated.
- [ ] Architecture and security documentation was updated when trust boundaries changed.
- [ ] Documented commands were checked against actual script and CLI names.

### Validation

- [ ] `./scripts/format.ps1`
- [ ] `./scripts/lint.ps1`
- [ ] `./scripts/test.ps1`
- [ ] `git diff --check`
- [ ] CI passed.
- [ ] Exact validation counts are recorded without inventing historical values.

### Manual acceptance

Describe only anonymous aggregate results. Keep private document IDs, content, hashes, provider secrets, and reviewer notes in ignored local records.
