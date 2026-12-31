# Proposal

## Why

分步清理容易漏算新文件，临时对跑会干扰检查，提交限长可能截断暂缓理由。

## What Changes

- 按基线复核报告和提交说明中的统计，区分回归失败与等价性验证，分开核对临时文件的两种忽略条件。
- 预检完成提交，允许长暂缓记录按行续写，兼容历史单行 JSON。

## Non-goals

不自动提交或改写历史，不修改项目忽略配置，不增加验证命令。

## Capabilities

### Modified Capabilities

- `rules-layer-setup`：按基线复核报告和提交说明中的统计，区分回归失败与等价性验证，分开核对临时文件的两种忽略条件。

## Impact

调整 `skills/rulemason/cleanup.md` 和模板测试。新接入和执行更新的项目会取得新指引。
