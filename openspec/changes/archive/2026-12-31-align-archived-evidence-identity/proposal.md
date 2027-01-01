# Proposal

## Why

归档目录自动增加日期前缀，导致单份验收误拒原始记录。巡检只核对检查项，错放其他变更记录也可能通过。

## What Changes

- 活动变更、归档目录和巡检统一核对身份和必需项。
- 没有归属字段的历史归档仍可读取，提示无法确认归属。

## Non-goals

不修改任何旧证据或目录，不放宽路径检查，不改变巡检的退出码和下一步。

## Capabilities

### New Capabilities

### Modified Capabilities

- `run-result-check`：日期前缀与旧归档归属。
- `rulekit-cli`：巡检复用归档归属判断。

## Impact

验证模块、巡检、专项测试和双语说明。
