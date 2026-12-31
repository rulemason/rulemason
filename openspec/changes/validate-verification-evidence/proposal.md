# Proposal

## Why

历史验证记录可以具备所有标题却缺少逐项失败原因。现有预设只检查章节，无法验证必需项、复跑和汇报结论能否相互印证。

## What Changes

- 增加可选的结构化验证证据预设，输出 Markdown 摘要或沿用现有 JSON 报告。
- 分开核实检查范围、必需项、失败首因和复跑证据。

## Non-goals

不分析自然语言真伪，不执行记录内命令，不改变旧预设、巡检、判断和归档行为。

## Capabilities

### New Capabilities

### Modified Capabilities

- `run-result-check` 增加显式结构化验证记录对照。

## Impact

增加命令行预设、核验模块、用例与双语说明。无需更新项目种子文件。
