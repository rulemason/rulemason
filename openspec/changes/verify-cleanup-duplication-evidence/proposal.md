# Proposal

## Why

查重要求固定参数、排除测试并区分检测下限，当前仍靠人工抄录结果。未运行、工具失败、文件范围变化或摘要不符时容易误报零命中和改进。

## What Changes

- 清理报告增加只读查重核验，按原始输出复算，标记未测原因。
- 前后工具、版本、参数、上下文与生产范围可比时才计算差值，人工发现另列。

## Non-goals

不引入相似度算法，不执行或下载工具，不改队列排序与拟稿门槛。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：清理查重证据与同口径对照。

## Impact

清理报告脚本、技能指引、双语 README、回归测试。
