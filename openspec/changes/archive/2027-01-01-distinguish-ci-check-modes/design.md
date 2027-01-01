# Design

## Context

src/rulemason/ci_steps.py:411–425 对非测试检查只比较前缀。ruff check . --show-files 只列出文件。

## Goals / Non-Goals

巡检分开报告 Ruff 与自身命令的查询和范围差异，保留展示选项及失败处理提示。不执行命令，不解释第三方脚本，不改退出码与下一步。

## Decisions

### 区分 CI 查询、检查与范围变化

先区分已知查询，再对照命令表，只有已知展示选项可忽略。否决只检查参数数量，因为输出格式不改变执行范围。

## Risks / Trade-offs

- [缩小检查范围被当作执行全量] → 不能证明等价时提示核实，保留相同范围的其他完整步骤。

## Migration Plan

先以隔离样例回归，再核对仓库实际记录。回滚时恢复本批前的实现、测试和说明，项目记录无需迁移。

## 改动估计

src/rulemason/ci_steps.py 约 65 行，tests/test_ci_steps.py 约 65 行，README.md 和 README.en.md 各约 3 行。本变更下 proposal.md、design.md、tasks.md、规格增量、verification.md 各约 25 行，verification.json 约 150 行。
