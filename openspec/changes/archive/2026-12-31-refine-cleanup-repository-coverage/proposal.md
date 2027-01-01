# Proposal

## Why

仓库级诊断把元数据、锁文件、许可证、链接与可执行入口混在未知文件里。一次只看第一个路径，不能判断还有哪些风险。

## What Changes

- 分开常见元数据、配置、链接与可执行入口，列全待核对路径和原因。
- 按次确认非生产文件并重算，生产标记优先。查重复用测试和生产分类。

## Non-goals

不自动排除未知源码，不跟随链接，不持久化用户选择，不改变排序权重。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：清理诊断按文件用途列示全部待核实项。

## Impact

影响技能清理脚本、两份 README、清理说明及回归样例。旧队列参数保留。
