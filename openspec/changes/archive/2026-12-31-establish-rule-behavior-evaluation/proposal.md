# Proposal

## Why

规则文本测试能发现误删，无法证明模型在真实请求里是否遵循。缺条件和任务失败也容易混入成功样本。

## What Changes

- 固定八类样例和评分依据，用同一客户端对照新旧规则。
- 保留可复核的行为证据与运行成本，离线回放时区分未完成。

## Non-goals

不接入 CI，不随安装包分发，不自动调用付费服务，不将样本外推为普遍效果。

## Capabilities

### New Capabilities

### Modified Capabilities

- `shared-code-style` 为本仓库规则变更提供行为对照方法。

## Impact

仅新增本仓库内部评估材料，真实会话单独按授权运行。
