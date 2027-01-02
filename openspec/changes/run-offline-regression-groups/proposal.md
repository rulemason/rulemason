## Why

默认测试未覆盖文案键和多轮证据试验。浅克隆直接跑完整评估又会因缺少历史标签产生多项失败。

## What Changes

在 PR、main 和标签构建中单列独立回归，历史对照单独检查前提并明确缺少的标签。

## Non-goals

不调用模型，不获取远端历史，不改变试验评分、默认收集范围或分发包范围。

## Capabilities

### Modified Capabilities

- `repo-ci`：分组执行仓库离线回归。

## Impact

.github/workflows/ci.yml 与 .github/workflows/publish.yml 及离线回归测试和说明。无需迁移项目配置。
