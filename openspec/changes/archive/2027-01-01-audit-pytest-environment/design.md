# Design

## Context

src/rulemason/ci_steps.py:31–54 未保留 YAML 环境，行内赋值在第 130 行处理。tests/test_ci_steps.py:235–246 要求行内非空赋值仍提示无法确认。

## Goals / Non-Goals

静态核对工作流、任务、步骤与组合动作继承的 PYTEST_ADDOPTS，定位可疑步骤且隐藏环境值。不读取本机环境，不求值表达式，不改退出码和下一步，不执行脚本。

## Decisions

### 核对 CI 中 pytest 的环境选项

只保留选项的分类，较近的设置覆盖上层，显式空值取消继承。保持行内非空赋值的保守判定。否决记录完整环境映射或执行展开，因为既会暴露敏感值，也依赖运行环境。

## Risks / Trade-offs

- [泄露变量或错误继承] → 提示只包含位置和固定原因，按步骤单独计算，并覆盖相邻任务和组合动作。

## Migration Plan

先以隔离样例回归，再核对仓库实际记录。回滚时恢复本批前的实现、测试和说明，项目记录无需迁移。

## 改动估计

src/rulemason/ci_steps.py 约 110 行，src/rulemason/check.py 约 15 行，tests/test_ci_steps.py 约 105 行，README.md 与 README.en.md 各约 4 行。本变更下 proposal.md、design.md、tasks.md、规格增量、verification.md 各约 25 行，verification.json 约 150 行。
