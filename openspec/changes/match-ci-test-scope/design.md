# Design

## Context

src/rulemason/ci_steps.py:259–301 将测试别名压缩为 pytest。src/rulemason/check.py:1394–1404 按子串跳过命令。

## Goals / Non-Goals

巡检区分测试入口、目录和筛选，保留展示参数兼容及标注不允许跳过的命令。不执行工作流，不修改退出码、next.code 或其他检查的匹配规则。

## Decisions

### 核对测试入口与执行范围

沿用分词和工作目录比较，只对明确的 make test 保留别名。对 pytest 区分展示参数、只收集或查询、选择范围与未知选项。否决按命令前缀一律通过，因为附加筛选会缩小范围。

## Risks / Trade-offs

- [自定义参数含义难判断] → 无法证明等价时提示无法确认，保持原命令可见。

## Migration Plan

先在隔离样例和本仓库验证，再随常规版本分发。回滚时恢复本批之前的实现、测试和说明，无数据迁移。

## 改动估计

src/rulemason/ci_steps.py 约 75 行，src/rulemason/check.py 约 8 行，tests/test_ci_steps.py 约 55 行，双语 README 各约 4 行。本批变更文档每份约 25 行。
