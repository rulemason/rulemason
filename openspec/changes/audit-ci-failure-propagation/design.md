## Context

src/rulemason/ci_steps.py:260–296 仅识别直接回退到 true、冒号及 Ruff 忽略退出码。实测 bash -e 执行 false 后接管道 cat 返回 0，增加 -o pipefail 返回 1。

## Goals / Non-Goals

区分覆盖结论和失败提示，按步骤有效的 shell 设置核对管道与直接回退。不运行项目脚本，不展开动态表达式，不改变退出码和下一步。

## Decisions

### 识别 CI 管道和简单失败回退

依据 GitHub Actions 的默认设置和显式 shell 模板，跟踪直接的 pipefail 开关。否决见到管道就提示，因为明确开启时上游失败可以传到末端。

## Risks / Trade-offs

- [误判复杂脚本或回显参数] → 仅提示固定原因和位置，未知设置需核实，保留引号与替换边界。

## Migration Plan

先用隔离样例验证，再跑全量回归。回滚时恢复本批前的实现、测试和说明，不改接入项目。

## 改动估计

src/rulemason/ci_steps.py 约 100 行，tests/test_ci_steps.py 约 90 行，README.md 与 README.en.md 各约 3 行。本变更下方案、设计、规格、任务、验证记录各约 25 行，验证证据约 120 行。
