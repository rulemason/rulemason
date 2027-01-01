# Proposal

## Why

两个分支各跑一半检查也会显示齐全。命令已配置时还需知道失败能否继续。

## What Changes

按明确触发范围核对命令，单列失败可能不阻断的配置证据。

## Non-goals

不调用平台接口，不执行脚本，不改变退出码或下一步。

## Capabilities

### Modified Capabilities

- `rulekit-cli`：按触发范围核对 CI 并提示失败处理。

## Impact

src/rulemason/ci_steps.py 约 160 行，src/rulemason/check.py 约 15 行，tests/test_ci_steps.py 约 95 行，双语 README 各约 4 行。
