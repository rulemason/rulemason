# Design

## Context

`rules/workflow-gates.md:47-66` 规定材料和两轮上限。`rules/agent-coding-caution.md:12` 要求先复现。`tests/test_templates.py:462-504` 固定只读审查边界。

## Goals / Non-Goals

给阻断和测试有效性提供可核对的依据。保留原文契约及最少权限。

## Decisions

### 让实现者复核

实现者随材料传递检查项，由审查者指出依据。否决给审查者命令权限，避免扩大访问范围。

### 只对新改测试做双向判断

既问能否查错，也问等价改写是否仍能通过。否决统一禁止原文断言，规则文字本身可能是交付契约。

## Risks / Trade-offs

- [危险复现产生副作用] → 安全问题只做安全推演或隔离验证，证据不足保留阻断。
- [复盘演变为第三轮] → 第二轮后仍有阻断即停。

## Migration Plan

先用错误样例核对审查要求，再更新隔离项目。回滚时恢复原检查点并刷新副本。

## 改动估计

`rules/workflow-gates.md` 约 30 行，`tests/test_templates.py` 约 38 行。本变更 proposal、design、tasks、verification 各约 30 行，每份规格增量约 30 行。
