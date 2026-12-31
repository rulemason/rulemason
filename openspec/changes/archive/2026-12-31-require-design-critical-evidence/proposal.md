# Proposal

## Why

方案即使列出背景出处，也可能把关键假设写成已确认的安全结论。例如更新配置时能否保留已有自定义规则，取决于实际合并路径。

## What Changes

- 仅高风险决策写明依赖的关键事实、证据和未核实部分。
- 让已有项目能预览、核对并追加设计规则。

## Non-goals

不为普通小改动增加章节，不新增判断规则、命令或自动执行验证。

## Capabilities

### New Capabilities

### Modified Capabilities

- `artifact-rules` 约定高风险决策的证据和升级方式。

## Impact

涉及基础写法、本仓库配置和测试。项目自定义规则、上下文和命令继续保留。
