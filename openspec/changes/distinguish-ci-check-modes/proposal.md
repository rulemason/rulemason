# Proposal

## Why

工作流只显示帮助、文件或配置也能满足检查命令前缀，维护者无法发现实际没有配置检查，额外筛掉规则时也看不到范围变化。

## What Changes

巡检分开报告 Ruff 与自身命令的查询和范围差异，保留展示选项及失败处理提示。

## Non-goals

不执行命令，不解释第三方脚本，不改退出码与下一步。

## Capabilities

### Modified Capabilities

- `rulekit-cli`：区分 CI 查询、检查与范围变化。

## Impact

src/rulemason/ci_steps.py 约 65 行，tests/test_ci_steps.py 约 65 行，README.md 和 README.en.md 各约 3 行。
