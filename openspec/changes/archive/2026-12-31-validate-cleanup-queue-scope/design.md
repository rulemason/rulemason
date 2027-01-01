# Design

## Context

在技能脚本 cleanup-report.mjs 中，queueOptions（864 行）接收点号，loadPlan（317 行）拒绝点号。history（128 行）保留缺口，但 nextModule（947 行）只看第一项。第 25 批排序与测试排除仍需保留。

## Goals / Non-Goals

保证推荐路径可用于同一范围的计划，让使用者区分没有候选和无法判定。不保存进度，不增加语言探针。

## Decisions

### 根范围归一

点号单独出现时与省略模块相同，先检查重叠。计划、快照与拟稿共用模块路径约束。否决把点号直接写进计划，因为会把不同模块并为一次提交。

### 披露覆盖和待核实原因

逐请求范围统计扫描数、支持数、生成副本和未支持文件，保留原有各类路径明细。缺失范围、仅未支持文件、没有候选但仍有未覆盖文件、相关历史待核实或队首硬指标不完整时提示 review，不给可执行命令。待提交路径保留原有提示，软指标缺口单列。否决遇到任意未支持文件就阻断有效候选，因为仓库常含说明文档。

## Risks / Trade-offs

- [误判完成] → 用缺失、仅未支持、仅测试、暂缓、抽样、浅克隆及分步记录验证。
- [推荐路径不可用] → 以显式根目录、文件、中文空格与异常路径走隔离 Git 和真实快照拟稿。

## Migration Plan

现有队列调用者识别 review 后先补证再重算。回滚脚本和使用说明，无持久化数据迁移。

## 改动估计

cleanup-report.mjs 约 120 行，cleanup.md 约 5 行，tests/test_cleanup_scope.py 约 160 行，README.md 和 README.en.md 各约 8 行。proposal、design、tasks、verification.md、verification.json 及每份规格各约 45 行。
