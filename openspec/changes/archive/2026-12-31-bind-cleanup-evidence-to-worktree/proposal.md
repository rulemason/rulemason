# Proposal

## Why

暂存区和工作区可能在同一提交号下继续变化，旧结果无法证明覆盖了当前内容。

## What Changes

- 增加只读文件摘要，按验证时的范围比较拟稿目标，报告失效原因与补验清单。
- 区分工作区预览与暂存区交付，保留缺少摘要的旧记录供查阅。

## Non-goals

不复制源码、写入索引、执行记录命令、自动补跑或维护后台服务。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 增加验证证据与文件内容对照。

## Impact

清理报告、技能指引和隔离测试。旧证据仍可统计，拟稿需补验。
