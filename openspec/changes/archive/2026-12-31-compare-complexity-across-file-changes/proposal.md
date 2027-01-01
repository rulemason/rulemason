# Proposal

## Why

两侧覆盖完整时，纯改名或文件增删仍会因清单不同被拒绝。直接比较总数又会把删除误报为降复杂度。

## What Changes

- 先独立核实快照，再按同路径、纯改名、新增、删除和待核对分列。
- 仅在配对文件内比较函数，补充取数说明和回归。

## Non-goals

不推测相似度，不改变查重差值或跨提交条件。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：文件变化时区分完整测量和可比范围。

## Impact

影响随 skill 分发的清理脚本和中英文说明，旧清单相同时保留历史回读。
