# Proposal

## Why

仅搜索名字容易误删内部调用仍在使用的代码。移除参数和文件还会影响调用方、求值副作用及语言资源。

## What Changes

- 先核对调用证据，列出删除候选、保留理由和模块外影响，再确认重构计划。
- 删除界面文件后，按原文件实际使用的键提示待核对项。

## Non-goals

不自动扩大清理范围，不自动删除文案键，不引入新的静态分析依赖。

## Capabilities

### Modified Capabilities

- `rules-layer-setup`：先核对调用证据，列出删除候选、保留理由和模块外影响，再确认重构计划。

## Impact

调整 `skills/rulemason/cleanup.md` 和模板测试。新接入和执行更新的项目会取得新指引。
