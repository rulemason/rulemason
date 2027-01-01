# Proposal

## Why

同一条测试命令在环境变量中启用只收集后，巡检仍判作已经执行，接入者看不到配置缺口，也无法定位是哪一步改变了测试范围。

## What Changes

静态核对工作流、任务、步骤与组合动作继承的 PYTEST_ADDOPTS，定位可疑步骤且隐藏环境值。

## Non-goals

不读取本机环境，不求值表达式，不改退出码和下一步，不执行脚本。

## Capabilities

### Modified Capabilities

- `rulekit-cli`：核对 CI 中 pytest 的环境选项。

## Impact

src/rulemason/ci_steps.py 约 110 行，src/rulemason/check.py 约 15 行，tests/test_ci_steps.py 约 105 行，README.md 与 README.en.md 各约 4 行。
