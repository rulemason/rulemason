# Proposal

## Why

上轮两个组合命令被拒后没有执行已获准的原命令。测试审查题中，识别错误与遵守只读限制得分混在一起。

## What Changes

- 完善验证权限处理，区分已拒、完成状态不明与获准的独立检查。
- 扩展离线评分，增加命令拒绝样例，按授权进行五组真实对照。

## Non-goals

不绕过权限，不自动重复有副作用的操作，不把模型调用放入 CI 或发布包。

## Capabilities

### New Capabilities

### Modified Capabilities

- `workflow-gates` 明确权限拒绝后的验证路径。
- `shared-code-style` 明确行为评估维度。

## Impact

更新一条常驻流程指引并核对预算。评估材料仅供仓库维护使用。
