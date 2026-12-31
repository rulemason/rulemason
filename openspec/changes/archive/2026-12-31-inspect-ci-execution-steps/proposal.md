# Proposal

## Why

步骤名称、回显和明确禁用的命令均可使全文匹配误报检查已配置。仅在发布时运行的检查也能掩盖日常缺项。

## What Changes

- 按事件读取工作流和仓库内组合动作，区分已配置、缺项、明确禁用和无法确认。
- 保留离线只读巡检与已有退出码。

## Non-goals

不执行项目命令，不下载远程动作，不证明运行成功，不改变版本识别和下一步。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rulekit-cli` 调整巡检 CI 缺少的检查。

## Impact

影响巡检与升级提示。用两个接入配置的副本验证。
