# Design

## Context

`tests/test_lint_coverage.py:74-82` 在无 Node 或探针退出 77 时跳过。`.github/workflows/ci.yml:24-26` 与 `.github/workflows/publish.yml:18-20` 未准备依赖。

## Goals / Non-Goals

让三条入口的必需探针实际运行，允许开发者离线运行其余测试。

## Decisions

### 在仓库内共用验证步骤

本地组合动作准备固定版本的 Node 和 ESLint，两个入口各自显式运行 Ruff 和 pytest 供命令表巡检识别，保留 test 与 build 名称。否决在测试中下载依赖，会影响本地离线运行。

### 明确必需模式

组合动作固定 Node 和 ESLint 的必需版本，其他测试可按条件跳过。否决一律拦截跳过，会误伤其他平台用例。

## Risks / Trade-offs

- [临时依赖影响项目识别] → 在运行器临时目录安装并禁止依赖脚本。
- [入口配置漂移] → 同时测试两个工作流引用同一动作。

## Migration Plan

先验证缺失路径，再模拟执行本仓库动作。回滚时还原工作流和测试，移除本地组合动作。

## 改动估计

两个工作流各约 4 行，`.github/actions/verify/action.yml` 约 30 行，`tests/test_lint_coverage.py` 约 55 行，`tests/lint-coverage.mjs` 约 5 行。本变更 proposal、design、tasks、verification 各约 30 行，每份规格增量约 30 行。
