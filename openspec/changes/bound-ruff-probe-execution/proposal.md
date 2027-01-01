# Proposal

## Why

Node 22 实仓扫描曾停在 Ruff 取数，清理诊断和增量审查共用的同步调用没有等待上限。读写大文件或工具无响应时用户拿不到结果。

## What Changes

- 独立处理 Ruff 的异步输入输出，每次调用限时，强制结束超时子进程。
- 队列区分硬、软指标缺失，增量检查保留未测原因。补充大输入与受控停滞回归。

## Non-goals

不更换 Ruff，不改变复杂度阈值和命令格式，不修改 Git 和前端探针的行为。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：限制 Ruff 探针等待并保留缺测原因。

## Impact

清理技能的复杂度脚本、测试与双语说明。
