# Proposal

## Why

同一份验证记录需要人工重数结果，巡检只看标题会遗漏真实失败，也会把明确写了全量通过数量的旧记录报成缺项。

## What Changes

- 给验证预设增加可读结论、计数、首因和补跑汇总。
- 最近归档有同目录原始记录时重新核验，历史记录保留文字检查。

## Non-goals

不代跑命令，不修改归档，不改变巡检退出码、下一步、旧预设或归档关卡。

## Capabilities

### New Capabilities

### Modified Capabilities

- `run-result-check`：汇总验证证据。
- `rulekit-cli`：巡检优先核对结构化归档记录。

## Impact

仅涉及验证预设、巡检、命令行、对应测试和双语说明。接入项目不需要迁移。
