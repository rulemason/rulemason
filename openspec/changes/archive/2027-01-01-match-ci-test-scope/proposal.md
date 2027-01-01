# Proposal

## Why

单个前端命令或指定目录会被无关的 pytest 调用覆盖，维护者可能漏配检查。

## What Changes

巡检区分测试入口、目录和筛选，保留展示参数兼容及标注不允许跳过的命令。

## Non-goals

不执行工作流，不修改退出码、next.code 或其他检查的匹配规则。

## Capabilities

### Modified Capabilities

- `rulekit-cli`：核对测试入口与执行范围。

## Impact

src/rulemason/ci_steps.py 约 75 行，src/rulemason/check.py 约 8 行，tests/test_ci_steps.py 约 55 行，双语 README 各约 4 行。
