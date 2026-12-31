# Proposal

## Why

清理结果可复算后，仍可能在交付时写错阶段、丢掉历史暂缓理由、漏查范围外路径或交付无法通过项目校验的长行。

## What Changes

- 新增只读拟稿模式，按计划、历史与复算证据生成完整提交说明，核对范围和暂缓项。
- 显式启用本地提交说明检查，保留未通过的原文。

## Non-goals

不执行提交、暂存或下载，不从证据读取可执行路径，不替用户批准暂缓和范围变化。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 增加清理拟稿与交付检查。

## Impact

仅清理技能、报告脚本和测试。原历史及复算模式不受影响。
