# Proposal

## Why

清理队列、暂缓项和跨阶段统计依靠人工解析 Git 记录。错误路径、重命名和重复统计容易造成漏项。

## What Changes

- 在清理技能内分发只读报告脚本，核对完成、阶段、暂缓与历史冲突。
- 从原始基线计算工作区最终变化和来源，按需复用已有复杂度报告，缺证单列。

## Non-goals

不新增公开子命令或进度库，不自动提交、删除或改写历史，不替代用户确认。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 清理报告按实际历史与最终范围取证。
- `rulekit-cli` 随技能分发只读辅助脚本。

## Impact

更新技能副本清单、指引和回归测试。既有检查点、日常巡检和现有报告调用保持不变。
