# Design

## Context

清理技能要求保留实测范围，但 complexity-report.mjs 从诊断数组直接汇总，stats 未校验预期清单。改前的空输入反例在有三个脚本的范围返回零且没有缺口。

## Goals / Non-Goals

区分已测、无对象、工具失败和无法核实。只处理离线记录，不改变阈值。

## Decisions

### 范围取证

复用 stats 的复杂度选项和现有两侧解析器，新增仓库外目录输入。按 ESLint 逐文件记录和 Ruff 的实际文件输出核对清单及摘要。否决只看告警列表，因为无函数文件可能没有任何告警。

### 保留兼容

旧参数输出附未核实提示，明确缺口。新格式按侧给出原因，不完整时不生成比较表。否决把未测计零，因为会伪造改善。

## Risks / Trade-offs

- [误报零] → 测试遗漏、重复、忽略、工具失败和实际零超标。
- [跨平台路径] → 沿用按原始根解释路径的逻辑，拒绝跨出范围及重复的路径。

## Migration Plan

使用新格式需另存清单。回滚还原两份脚本及说明，原始输入不变。

## 改动估计

cleanup-report.mjs 约 115 行，complexity-report.mjs 约 95 行，test_metric_coverage.py 约 150 行，cleanup.md 约 3 行，两份 README 各约 25 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
