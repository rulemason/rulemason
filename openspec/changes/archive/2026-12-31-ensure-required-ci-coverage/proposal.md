# Proposal

## Why

发布和合并检查曾在跳过 ESLint 覆盖测试时仍通过，需要确保仓库自身的关键检查真正运行。

## What Changes

- 统一 PR、main 和发布构建的探针依赖及严格模式。
- 缺必需工具时失败，本地可选时列明跳过原因。

## Non-goals

不更改接入项目的工作流、命令或退出码，不禁止其他测试按条件跳过。

## Capabilities

### New Capabilities

### Modified Capabilities

- `repo-ci` 确定本仓库必需的 ESLint 覆盖检查。

## Impact

只改本仓库工作流、内部检查与测试。
