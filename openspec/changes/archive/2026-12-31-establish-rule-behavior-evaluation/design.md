# Design

## Context

`tests/test_templates.py:715-765` 验证规则文本。`git diff v0.8.58 v0.8.59 -- rules/workflow-gates.md openspec-base/artifact-rules.yaml` 可核对实验差异。

## Goals / Non-Goals

区分实际动作、输出和证据缺失。运行器只准备与汇总，模型执行由本次授权单独控制。

## Decisions

### 先固定题面与量表

同一题按旧新新旧准备四份副本。否决让模型自评分，依据实际工具记录和人工核对的交付物。

### 与产品隔离

从标签只读提取规则，评分标准不放进工作目录。否决在线 CI，避免外部额度和波动影响发布。

## Risks / Trade-offs

- [会话内容混入其他项目] → 只提供合成样例和公开规则，禁用外部工具。
- [缺失样本抬高分数] → 保留未完成并区分失败，变化不稳定时不下结论。

## Migration Plan

先离线验证样例生成和评分，再运行获授权的四个场景。回滚时移除内部评估目录。

## 改动估计

`evaluations/` 中 README 约 45 行、样例数据约 90 行、准备与回放脚本约 160 行、离线测试约 80 行。本变更 proposal、design、tasks、verification 各约 30 行，每份规格增量约 30 行。
