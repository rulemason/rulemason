# Proposal

## Why

其他模块的同名函数会掩盖真实入口，同文件独立调用也会漏列。

## What Changes

公开入口、其他模块本地同名调用分列，补充同文件 JavaScript 独立调用线索。

## Non-goals

不引入新解析依赖，不执行接入项目源码，不决定删除。

## Capabilities

### Modified Capabilities

- `rules-layer-setup`：区分清理候选的入口、同名和直接调用。

## Impact

skills/rulemason/cleanup-report.mjs 约 125 行，tests/test_cleanup_references.py 约 90 行，skills/rulemason/cleanup.md 及双语 README 各约 6 行。
