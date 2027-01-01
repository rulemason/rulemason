# Proposal

## Why

提交变动会提前中止快照核对，掩盖文件漂移。仅提交说明也要求重测，现有证据又没有核实工具与配置。

## What Changes

- 同时报告提交、基线、输入、范围和文件差异。
- 显式选择隔离 Ruff 时核实两侧实际输出和运行条件，固定起点后只允许沿已核实的提交链复用。

## Non-goals

不放宽改前起点、不复用未核实配置的前端和查重指标，不改变暂存或拟稿检查。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：清理指标跨提交诊断与受限重验。

## Impact

影响清理脚本、隔离 Ruff 验证、双语说明。原有调用不启动额外进程。
