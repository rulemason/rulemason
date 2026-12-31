# Proposal

## Why

软指标多的模块会排在复杂度超标的模块前面，低潜力标签还可能隐藏后者。重复检测和测试目录范围不同会改变推荐结果。

## What Changes

- 统一诊断与收尾的候选范围、排序及未测口径。
- 限制抽样到前五个模块，补充只有阶段提交时的核对提示，固定查重参数。

## Non-goals

不自动提交，不另存队列，不修改项目的 lint 配置。

## Capabilities

### Modified Capabilities

- `rules-layer-setup`：统一诊断与收尾的候选范围、排序及未测口径。

## Impact

调整 `skills/rulemason/cleanup.md` 和模板测试。新接入和执行更新的项目会取得新指引。
