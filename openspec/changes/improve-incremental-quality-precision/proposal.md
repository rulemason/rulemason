# Proposal

## Why

现有增量审查只要遇到一个文件未测，就把其他文件的新增超标都标成可能移动。同一份报告也会把已存在的匿名超标和新增风险混在一起。

## What Changes

- 局部判断迁移风险，保留缺测证据，优先列出新增和继续恶化。
- 区分未用参数的用途线索，复核前端同行样本，保留只读模式。

## Non-goals

不自动删除参数，不默认启用同行检查，不增加依赖或改变常规巡检。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 提高按需审查的精度。

## Impact

更新已分发的报告脚本及 skill 指引，在两个隔离接入副本复测。
