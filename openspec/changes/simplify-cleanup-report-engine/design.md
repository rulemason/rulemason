# Design

## Context

cleanup-report.mjs 的 evidence（435 行）同时计算缺证、阶段结论和汇总，复杂度 31。另有 8 个函数超过 lint/eslint-base.mjs 中的 15。

## Goals / Non-Goals

保持已有结果，按行为边界拆分。只处理清理脚本，不改检查配置。

## Decisions

### 在原文件内分离判断

把读取、按项判断和汇总分开。否决新增分发文件，因为当前技能的文件清单已固定。

### 验证等价

以同一仓库和相同证据比较输出和退出码。否决单看函数行数，因为提前返回同样可能改变缺证顺序。

## Risks / Trade-offs

- [历史误判] → 重放旧计划、先后步骤、失败与暂缓用例。
- [遗漏新函数] → 用现有 ESLint 对整个脚本执行复杂度检查。

## Migration Plan

更新技能后沿用原用法。回滚脚本与新增测试即可。

## 改动估计

cleanup-report.mjs 约 300 行，test_cleanup_engine.py 约 75 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
