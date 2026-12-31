# Design

## Context

`openspec-base/artifact-rules.yaml:11` 对 Context 要求出处。`src/rulemason/check.py:582-593` 按完整条目查缺失。`src/rulemason/init.py:439-494` 按行追加条目并检查其他顶层配置是否等价。

## Goals / Non-Goals

让高风险决策的关键事实可以复核，保留小改动写法和项目现有配置。

## Decisions

### 在 design 中单独追加

将新要求独立成项，基础版和本仓库同时采用。否决替换 Context 原条目，旧项目只会追加缺项，替换将导致两种近似规则并存。

### 保留独立审查

评估依据是否支持结论需要理解上下文。否决新建判断规则或用关键词代替验证。项目定制内容应原样保留，依据是追加算法仅在尾部插行。实测范围见本次验证记录，其他配置形态未核实。

## Risks / Trade-offs

- [把方案推演误作实测] → 标明证据来源与未核实条件。
- [自定义写法被覆盖] → 验证差异、原文、重复更新及不支持的列表形态。

## Migration Plan

先用旧配置和自定义内容验证，再同步基础版与本仓库配置。回滚时撤回两处新条目，已接入的副本由项目确认后只撤回该项。

## 改动估计

`openspec-base/artifact-rules.yaml`、`openspec/config.yaml` 各 1 行，`tests/test_templates.py` 约 45 行。本变更 proposal、design、tasks、verification 各约 30 行，每份规格增量约 30 行。
