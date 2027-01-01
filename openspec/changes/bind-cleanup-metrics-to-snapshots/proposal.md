# Proposal

## Why

相同的查重文件在没有这些源码的仓库也能算出少两对、少 32 行。清单一致不能证明对应的是当前代码。

## What Changes

- 为两类指标留存两侧只读快照，重新核对基线、范围、输入和工作区文件。
- 将历史复算与可以用于本次汇报的结论分开，列出失效路径。

## Non-goals

不执行证据中的指令，不写源码、索引或进度，不证明外部工具确实运行。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：复杂度和查重证据核对代码归属。

## Impact

影响清理脚本、清理说明、两份使用文档和测试。旧记录仍可离线回读。
