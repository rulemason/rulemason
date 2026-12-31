# Proposal

## Why

缺少输入或规格依据的阻断意见会让实现者难以验证。只检查测试是否存在也会漏掉期望值来自被测实现的用例。

## What Changes

- 区分行为、需求和安全阻断依据，要求实现者验证修复。
- 审查测试能否发现错误、能否容许等价重构。同一检查连续失败时验证共同假设。

## Non-goals

不增加审查轮数，不允许审查者执行命令，不要求全仓变异测试或重写旧用例。

## Capabilities

### New Capabilities

### Modified Capabilities

- `workflow-gates` 细化独立审查和连续失败处置。

## Impact

影响工作流正文及其契约测试。保留原有工具权限和自动修复范围。
