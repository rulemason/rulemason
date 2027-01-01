# Proposal

## Why

清理队列默认不测测试文件，复杂度快照却按后缀全收。仅修改测试函数也会出现超标从 1 降到 0，可能被误读为生产改善。

## What Changes

- 显式选择生产或含测试范围，沿用队列分类并分开列数。
- 复核两侧标记与清单，旧记录保留全范围语义。

## Non-goals

不改变查重的生产限制，不保存排除项，不给旧证据补标生产用途。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：复杂度清理证据核对生产范围。

## Impact

清理技能脚本、使用说明和测试。保留旧参数和全范围测量。
