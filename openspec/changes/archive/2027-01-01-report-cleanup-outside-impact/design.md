# Design

## Context

skills/rulemason/cleanup-report.mjs 第 1305 行核对范围外清单，第 1464 行保留实际路径，第 1575 行交付结果未展示该清单。

## Goals / Non-Goals

交付预览逐文件核对范围外影响，列明来源和可选的人工说明。

不修改提交正文、授权方式或旧计划格式，不替用户判断副作用。

## Decisions

### 交付预览列出跨模块影响

继续以 outside 为唯一确认清单，在拟稿同一次路径检查中区分基线到当前提交、暂存区和工作区，交付展示三组记录。否决由说明推定确认，因为说明可能只是在调查风险。

## Risks / Trade-offs

- [把已撤回的提交误记为当前待提交] → 各来源分别按 Git 端点计算，注明并非逐提交历史。

## Migration Plan

先验证隔离样例和旧用法，再随常规版本分发。回滚时恢复本批之前的实现和说明，保留用户原始记录。

## 改动估计

skills/rulemason/cleanup-report.mjs 约 60 行，tests/test_cleanup_delivery.py 约 85 行，清理说明及双语 README 各约 10 行。本次变更文档每份约 40 行。
