# Proposal

## Why

只查文件外引用会漏掉同文件的真实调用，统计同名实现又会混入接口声明。

## What Changes

给明确点名的候选提供固定提交上的只读检索，区分同文件、其他生产文件、测试与待核实位置。

## Non-goals

不决定删除，不证明外部无人使用，不运行项目代码，不新增常驻规则。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：按明确候选列出清理引用线索。

## Impact

skills/rulemason/cleanup-report.mjs 约 110 行，tests/test_cleanup_references.py 约 100 行，技能和双语 README 各约 10 行。
