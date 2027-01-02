## Context

pyproject.toml:73 只收集 tests。工作流 ci.yml:26 和 publish.yml:20 运行默认测试。evaluations/behavior.py:31–46 用案例版本读取本地标签。

## Goals / Non-Goals

在 PR、main 和标签构建中单列独立回归，历史对照单独检查前提并明确缺少的标签。不调用模型，不获取远端历史，不改变试验评分、默认收集范围或分发包范围。

## Decisions

### 分组执行仓库离线回归

独立回归紧接默认测试，正常传回失败状态。历史用例共享一次本地前提检查。否决在浅克隆中运行全部评估，因为标签缺失会产生与代码回归无关的多次失败。

## Risks / Trade-offs

- [历史资料不完整被视为通过] → 明确列出不可用的标签并以非零状态结束，独立组不受影响。

## Migration Plan

先用隔离样例验证，再跑全量回归。回滚时恢复本批前的实现、测试和说明，不改接入项目。

## 改动估计

.github/workflows/ci.yml 与 .github/workflows/publish.yml 各约 4 行，tests/test_lint_coverage.py 约 20 行，evaluations/test_behavior.py 约 40 行，evaluations/README.md 约 12 行。本变更下方案、设计、规格、任务、验证记录各约 25 行，验证证据约 120 行。
