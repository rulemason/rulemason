## Why

测试已执行但失败状态可能被管道末端或打印消息覆盖。

## What Changes

区分覆盖结论和失败提示，按步骤有效的 shell 设置核对管道与直接回退。

## Non-goals

不运行项目脚本，不展开动态表达式，不改变退出码和下一步。

## Capabilities

### Modified Capabilities

- `rulekit-cli`：识别 CI 管道和简单失败回退。

## Impact

src/rulemason/ci_steps.py 等文件。无需迁移项目配置。
