# Proposal

## Why

显式诊断根目录会推荐计划不接受的点号。路径拼错、只有未支持文件或历史待确认时，队列仍可能给出无待办或直接清理的建议。

## What Changes

- 根目录与默认分组一致，候选与计划共用路径约束。
- 说明每个请求范围的覆盖与排除原因，缺少范围或证据时提示复核。
- 用真实临时仓库验证从推荐到快照、拟稿的衔接。

## Non-goals

不执行清理，不保存队列，不改变日常巡检的 JSON、排序算法或查重能力。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：限定清理队列何时可以推荐、何时需要复核。

## Impact

清理报告、技能指引、双语说明与测试。
