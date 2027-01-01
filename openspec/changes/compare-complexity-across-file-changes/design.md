# Design

## Context

cleanup-report.mjs 在 measurementStatus 要求清单相同，导致增加一个已测文件也会丢掉原文件的比较。

## Goals / Non-Goals

保留各侧实测并解释组成变化。只比较确认的配对，不改变查重或提交约束。

## Decisions

### 验全优先

先逐侧与基线、工作区和未跟踪清单核对，再解释路径变化。否决直接取交集，因为会掩盖漏测。

### 只接受可证明的路径对应

同路径直接配对，纯改名要求内容在两侧唯一、模式相同且分组相同。否决直接信任 Git 改名，因为相似度不能证明内容相同。

### 独立列出增删

新增和移除单独显示超限数，模糊迁移列入待核对。否决沿用全量差，因为删文件会造成虚假改善。

## Risks / Trade-offs

- [有多处增删] → 无法排除跨范围迁移时拒绝给出改善结论。
- [历史证据缺快照] → 清单不同必须重新核验，两侧实测仍可查看。

## Migration Plan

回滚时撤回配对和展示变更，恢复原来的同清单约束。

## 改动估计

cleanup-report.mjs 约 170 行，complexity-report.mjs 约 40 行，test_metric_changes.py 约 150 行，cleanup.md 约 4 行，两份 README 各约 15 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
