# Design

## Context

src/rulemason/ci_steps.py:68–84 和 248–263 按事件合并。src/rulemason/update.py:42 只消费缺项。

## Goals / Non-Goals

按明确触发范围核对命令，单列失败可能不阻断的配置证据。不调用平台接口，不执行脚本，不改变退出码或下一步。

## Decisions

### 按触发范围核对 CI 并提示失败处理

以事件和明确的分支或标签分组，保留来源。允许失败的证据独立列示。否决把允许失败直接列为缺项，因为这会误导更新提示并掩盖实际配置。

## Risks / Trade-offs

- [路径与表达式无法穷举] → 分离条件范围，无法证明时给复核提示，不推断分支保护。

## Migration Plan

先在隔离样例和本仓库验证，再随常规版本分发。回滚时恢复本批之前的实现、测试和说明，无数据迁移。

## 改动估计

src/rulemason/ci_steps.py 约 160 行，src/rulemason/check.py 约 15 行，tests/test_ci_steps.py 约 95 行，双语 README 各约 4 行。本批变更文档每份约 25 行。
