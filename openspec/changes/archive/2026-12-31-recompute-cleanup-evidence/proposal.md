# Proposal

## Why

清理报告已经能核实文件差异，但场景、观测项和人为植入仍靠手工去重。多次复跑会掩盖漏项。

## What Changes

- 增加只读 evidence 入口，按原始计划复算结果，保留来源与缺口。

## Non-goals

不执行证据命令，不保存状态，不改变已有历史与差异命令。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 增加跨步骤结构化清理证据复算。

## Impact

清理技能、报告脚本和隔离用例，不改变常驻规则或依赖。
