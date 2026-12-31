# Design

## Context

`tests/test_lint_coverage.py:74-82` 缺 Node 或 ESLint 时跳过。`skills/rulemason/cleanup.md:58` 已保存改前证据。普通变更按 `rules/workflow-gates.md:36` 汇报各步。

## Goals / Non-Goals

让读者能补跑缺项并核对失败变化。不自动执行补跑。

## Decisions

### 将环境事实留在项目命令表旁

确认后只补本地事实。否决扫描环境变量，避免收集凭据和写入不相关配置。

### 沿用完成汇报

以实际输出逐项判断，保留失败与缺项。否决只读退出码，跳过也能返回零。

## Risks / Trade-offs

- [额外文字挤占常驻预算] → 合并原有汇报要求并复测上限。
- [命令包含敏感值] → 只记脱敏内容，保留原有命令。

## Migration Plan

先验证新旧正文和两套隔离项目，再由正常更新分发。回滚时恢复旧正文和技能，保留用户确认的项目事实。

## 改动估计

`rules/workflow-gates.md` 约 12 行，`skills/rulemason/SKILL.md` 约 6 行，`tests/test_templates.py` 约 35 行。本变更 proposal、design、tasks、verification 各约 30 行，每份规格增量约 30 行。
