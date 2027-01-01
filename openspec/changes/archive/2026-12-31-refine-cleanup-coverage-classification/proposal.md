# Proposal

## Why

本仓库的 8 份 JSON 测试夹具在明确指定测试范围后仍触发生产复核。只引用外部脚本的页面也与内联脚本未测混在一起。

## What Changes

- 分类时优先应用显式范围，区分测试夹具、资源、配置和未测生产文件。
- 区分无内联脚本、已测与仍需核实的 HTML，保留待查路径与原因。

## Non-goals

不自动安装工具，不忽略未知生产源码，不改变日常巡检和阈值。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：补充清理队列范围披露与 HTML 取数边界。

## Impact

清理队列、前端探针调用、技能说明、双语 README 和回归。
