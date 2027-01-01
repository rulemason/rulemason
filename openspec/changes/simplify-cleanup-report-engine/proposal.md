# Proposal

## Why

诊断队列实测技能内有 9 个函数超过复杂度 15，证据汇总最高为 31。阶段核验与最终验收混在同一段逻辑中，维护时容易漏判。

## What Changes

- 按职责分离计划、阶段、快照、统计、暂缓与命令解析。
- 增加复杂度上限检查和同输入对照，保留历史兼容。

## Non-goals

不改公开命令、结果、存储格式、阈值或分发文件清单，不引入新依赖。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：明确清理报告在内部重构下保持行为一致。

## Impact

清理报告脚本及专项测试。
