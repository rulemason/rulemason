# Proposal

## Why

清理拟稿与复杂度核验分开，测试简化、删除文件或旧读数容易被误写成生产改善。

## What Changes

在清理报告中提供只读交付预览，按本轮计划、最终验证、目标与可选的原始复杂度证据计算可引用读数和补测范围。

## Non-goals

不改变原拟稿行为，不执行提交、项目命令或自动采集，不扩大跨提交复用范围。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：在清理报告中提供只读交付预览，按本轮计划、最终验证、目标与可选的原始复杂度证据计算可引用读数和补测范围。

## Impact

skills/rulemason/cleanup-report.mjs 约 120 行，tests/test_cleanup_delivery.py 约 160 行，技能说明和双语 README 各约 15 行。
