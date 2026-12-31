# Proposal

## Why

同一套测试在缺少可选工具时仍能成功退出。普通变更只记最终结果，读者难以判断哪些检查真正执行过，哪些故障在改前出现。

## What Changes

- 补项目信息时确认测试前提和补跑方法。
- 在完成汇报中区分检查结果，并记录测试先行时的失败和复跑证据。

## Non-goals

不增加命令、退出码或强制环境检查，不自动更换环境或恢复旧代码。

## Capabilities

### New Capabilities

### Modified Capabilities

- `workflow-gates` 约定逐项验证证据。
- `rules-layer-setup` 补充项目命令表中的测试前提。

## Impact

影响共享检查点、搭建技能和分发测试。旧命令表继续可用。
