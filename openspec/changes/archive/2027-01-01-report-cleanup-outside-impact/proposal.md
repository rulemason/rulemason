# Proposal

## Why

拟稿能识别范围外路径，交付人仍要重新拼合计划与实际改动。

## What Changes

交付预览逐文件核对范围外影响，列明来源和可选的人工说明。

## Non-goals

不修改提交正文、授权方式或旧计划格式，不替用户判断副作用。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：交付预览列出跨模块影响。

## Impact

skills/rulemason/cleanup-report.mjs 约 60 行，tests/test_cleanup_delivery.py 约 85 行，清理说明及双语 README 各约 10 行。
