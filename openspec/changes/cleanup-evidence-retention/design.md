# Design

## Context

`skills/rulemason/cleanup.md:50` 把临时 worktree、长期清理笔记与需要在仓库运行的对跑测试写在同一步。第 52 行要求恢复时核对差异。主规格 `openspec/specs/rules-layer-setup/spec.md:361` 已有跨会话恢复场景，`tests/test_templates.py:237` 则直接断言旧的「仓库外的临时目录」措辞。

## Goals / Non-Goals

由用户在计划里确认一个下次能提供的位置。只读诊断继续在会话里给队列；改前数字、阶段证据及最终报告能从同一位置复查。

## Decisions

### 在现有清理计划里约定本轮目录

计划里列出清理范围、起点提交和证据目录；可以沿用用户已有的固定位置。在这一轮目录下按 `baseline`、`step N`、`final` 整理实际产生的记录。接手者从用户给出的位置读取，不扫描主机。否决统一指定系统临时目录，因为其生命周期不受本轮清理控制；也无需在项目配置里登记个人路径。

### 按用途决定保留期限

原始基线标明提交与测量口径；恢复时只对受影响的记录补测，和原始证据区分保存。临时 worktree 完成用途后照旧回收；仓库内对跑文件遵循现有 Git 和 lint 忽略约定。否决收尾时递归删除整轮目录，因为用户仍需要按报告复查数据。

## Risks / Trade-offs

- [不同轮次写到同一位置覆盖原始基线] → 在确认计划时辨明范围与起点，另选本轮位置，保留旧记录。
- [把留存的分步计划误认成完成清单] → 在恢复和收尾分别核对 Git；走查中保留一个只修改、尚未提交的步骤。

## 文件与预计改动行数

| 文件 | 预计改动行数 |
| --- | ---: |
| `skills/rulemason/cleanup.md` | 8 |
| `tests/test_templates.py` | 10 |
| 本变更的 `verification.md` | 25 |
| `openspec/specs/rules-layer-setup/spec.md`（归档时） | 20 |

## Migration Plan

发布后已接入项目沿用 `rulemason update` 刷新 skill。进行中的清理可将仍可读取的笔记保存在用户确认的位置，标明原始提交。回滚时恢复上一版 skill 与模板断言，用户已保存的证据仍可回读。
