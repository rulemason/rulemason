# Design

## Context

cleanup-report.mjs 第 368 至 407 行仅区分阶段和最终记录。两步计划在第一步只提供第二步记录，内存样例可交付。登记第二步但尚未生成该文件时却无法拟稿。

## Goals / Non-Goals

按实际步骤核验，保留失败阻断。不生成验证记录，不替用户确认范围。

## Decisions

### 只使用本步应验项

中间步骤允许用 stepRequired 按步号声明必需项，缺省沿用全部要求。拒绝越界编号。否决汇总所有非最终记录，因为后续成功不能替代当前验证。

### 将阶段要求纳入快照

计划实质改变需按影响复验，整体验收继续检查最终清单。保留原版无分步清单的摘要。否决忽略其他阶段已知失败，因为这会掩盖已有反例。

## Risks / Trade-offs

- [阶段记录混用] → 当前步骤取本步记录，历史失败单独保留，未来未执行的文件不提前索取。
- [不兼容旧计划] → 没有显式分步清单时保留原有最终验收能力。

## Migration Plan

先更新技能与脚本，再登记分步清单。回滚还原技能与脚本，分步范围改由人工核对，保留原始证据。

## 改动估计

cleanup-report.mjs 约 140 行，cleanup.md 约 4 行，tests/test_cleanup_stage.py 约 160 行，README.md 与 README.en.md 各约 6 行。本变更 proposal、design、tasks、verification.md、verification.json 及各规格文件各约 45 行。
