# Design

## Context

诊断与收尾原先按软指标排序，旧规格还要求逐模块抽样（`skills/rulemason/cleanup.md:19`、`openspec/specs/rules-layer-setup/spec.md:358`）。

## Goals / Non-Goals

让超标项和缺测项可见，保留干净工作区优先的顺序。不自动提交，不另存队列，不修改项目的 lint 配置。

## Decisions

### 沿用按需加载的清理流程

分组内先比较超标数，再比较软指标、行数、路径。部分覆盖使用已知下限。否决按最大值排序，单个极值会掩盖其余函数。查重采用 5 行、50 个 token 的固定起点，避免把跨工具结果合并。

## Risks / Trade-offs

- [测试目录挤入推荐或文件级豁免藏住超标] → 先划分生产文件，再用隔离取数和清单复核。

## Migration Plan

先在隔离接入项目验证，再随常规更新分发。回滚时恢复上一版 skill 并重新同步副本。

## 改动估计

修改 `skills/rulemason/cleanup.md` 约 10 行，`tests/test_templates.py` 约 20 行。
