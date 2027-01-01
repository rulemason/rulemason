# Proposal

## Why

在有脚本的范围给 stats 传两份空数组，改前改后均显示零超标且无缺口。原始告警无法证明工具覆盖了预期文件。

## What Changes

- 核对两侧工具版本、阈值、退出码和逐文件范围，分别披露未测和无对象。
- 保留旧报告读取，明确旧输入不可作为完整测量。

## Non-goals

不运行测量命令，不改复杂度阈值或日常巡检。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：复杂度报告的覆盖证据和缺口。

## Impact

清理报告与复杂度脚本、双语说明、技能和回归。
