# Design

## Context

清理脚本的 metricTargets 只过滤后缀，queue 与查重使用 testFile 和 fileGroup。

## Goals / Non-Goals

统一生产目标，分列测试与生产数字。保持全范围回读。

## Decisions

### 取数范围

在每侧记录 population，生产范围排除测试和副本，含测试范围分组。否决把旧清单直接认作生产，因为旧证据没有记录用途。

### 归属核对

复用生产优先分类及快照摘要，清单按范围重新枚举。否决只按传入文件计算，因为遗漏的源码无法识别。

## Risks / Trade-offs

- [空组误报零] → 按组注明文件清单，无对象用空值。
- [统计误用] → 同时输出用途和生产可用标记，口径冲突不放行。

## Migration Plan

新记录明确写入用途，回滚还原脚本和说明，旧证据仍可读取。

## 改动估计

cleanup-report.mjs 约 115 行，test_metric_scope.py 约 150 行，cleanup.md 约 4 行，两份 README 各约 15 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
