# Proposal

## Why

日常修改有文件级豁免时，项目 lint 可能漏掉新增的复杂函数。最高值下降也可能掩盖另一处恶化。

## What Changes

- 在已有 skill 提供显式请求的只读增量对照，覆盖 Python 和前端。
- 按函数比较复杂度，列出未用参数候选与试验性同行调用，说明未测范围。

## Non-goals

不改巡检命令、常驻规则、共享 lint 或 CI，不自动修代码或安装依赖。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup` 增加按需的增量质量审查。

## Impact

随 skill 分发。读取指定基线和本地改动，复用项目工具，保持原有四文件分发契约。
