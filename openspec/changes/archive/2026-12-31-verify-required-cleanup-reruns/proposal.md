# Proposal

## Why

场景早期通过而最终未执行时，旧报告仍可能允许完成拟稿，单项缺失还会遮掉其他类别的实测数据。

## What Changes

- 按清单区分阶段和最终验收，单列复跑、失败与缺口。
- 完成拟稿必须满足最终清单，保留明确豁免复跑的早期证据。

## Non-goals

不自动执行复跑，不覆盖历史失败，不更改日常巡检或归档条件。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 补充最终验证与分阶段证据要求。

## Impact

只修改清理技能、只读报告与用例。旧记录继续可读，未声明豁免时默认全部需要最终验证。
