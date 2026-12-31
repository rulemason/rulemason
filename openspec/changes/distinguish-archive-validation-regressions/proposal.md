# Proposal

## Why

严格校验只报告当前结果。跨两次归档对照时，失败规格总数相同也可能已换成新的问题。长度警告没有提供实际长度。

## What Changes

- 增加可选命令 `rulemason archive-check`，保存严格校验基线或与当前结果对照。
- 在隔离项目实际归档，核对旧问题、新问题、已消失问题与无法确认项。

## Non-goals

不执行归档或巡检，不修改主规格，不把旧问题改成自动放行，不改变默认归档顺序。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rulekit-cli` 增加独立的归档严格校验对照入口。
- `workflow-gates` 明确诊断与阻断的关系。

## Impact

命令行、测试和使用说明，随包安装。可选诊断依赖本机 OpenSpec，不改变接入项目副本。
