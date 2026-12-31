# Proposal

## Why

文件相同不代表验收要求相同。现有摘要未包含必需清单、阶段数或运行顺序，恢复清理时修改最终清单可能让早期证据被错误采用。

## What Changes

- 将验收计划版本、必需清单、最终清单、阶段数与有序运行摘要写入验证快照。
- 提示调整原因、影响与待复验项，保留正常追加和历史查阅。

## Non-goals

不证明记录真伪，不修改用户计划或执行验证，不自动生成旧快照。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：清理验证计划一致性。

## Impact

清理技能、脚本和隔离仓库测试。旧证据仍可查阅，拟稿前需按新计划验证。
