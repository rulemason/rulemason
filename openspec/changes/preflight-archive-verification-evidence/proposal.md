# Proposal

## Why

通用预设只验证声明的清单。同步删除审查声明和结果也能通过，等到归档后巡检才发现遗漏，批量操作可能已移动部分目录。

## What Changes

- 提供归档专用预设，按变更名检查结构化明细。
- 归档前只读预检整批任务、汇报和证据，保留原有归档后校验。

## Non-goals

不代跑验证，不自动移动目录，不改变旧归档、通用预设、巡检或严格校验的退出码。

## Capabilities

### New Capabilities

### Modified Capabilities

- `run-result-check`：归档证据预设。
- `rulekit-cli`：归档前批量检查。

## Impact

修改命令行、验证模块、巡检复用逻辑、共享归档步骤、双语文档与测试。更新共享副本后使用同版本命令。
