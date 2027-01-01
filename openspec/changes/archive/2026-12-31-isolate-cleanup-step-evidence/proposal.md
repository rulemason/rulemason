# Proposal

## Why

两步清理的第一步可以只凭第二步甚至第九步的记录拟稿，提前登记第二步却会误拦第一步。当前步骤与证据必须一致。

## What Changes

- 分步骤声明验收项，按当前步骤核对覆盖、缺证和文件绑定。
- 保留已知失败与最终验收约束，拒绝越界步骤和沿用已变更的计划。

## Non-goals

不执行记录命令，不自动提交，不改 Git 历史，不通过补写快照修复旧证据。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：清理证据按步骤隔离。

## Impact

清理脚本、按需技能、回归测试和双语说明。
