# Design

## Context

skills/rulemason/cleanup.md 第 51～52 行要求区分引用并保留实参行为。src/rulemason/judge/judge.py 第 426 行定义的函数在第 603 行仍由生产逻辑调用。

## Goals / Non-Goals

给明确点名的候选提供固定提交上的只读检索，区分同文件、其他生产文件、测试与待核实位置。

不决定删除，不证明外部无人使用，不运行项目代码，不新增常驻规则。

## Decisions

### 按明确候选列出清理引用线索

使用固定提交的 Git 文字检索，按现有生产与测试口径给出行号和线索，声明与调用形态分开。否决按仓库外部引用次数判死代码，因为同文件调用和公开导出都可能被遗漏。

## Risks / Trade-offs

- [动态分派或同名误命中] → 所有结论仅供保留或人工核实，明确列出范围和未覆盖情况。

## Migration Plan

先验证隔离样例和旧用法，再随常规版本分发。回滚时恢复本批之前的实现和说明，保留用户原始记录。

## 改动估计

skills/rulemason/cleanup-report.mjs 约 110 行，tests/test_cleanup_references.py 约 100 行，技能和双语 README 各约 10 行。本次变更文档每份约 40 行。
