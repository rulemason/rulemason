# Design

## Context

cleanup-report.mjs 已有工作区普通文件摘要、Git 索引及差异核对，查重与复杂度缺少对应的代码依据。

## Goals / Non-Goals

两侧实测、口径可比且文件仍吻合才可用于交付。不要求旧证据补录。

## Decisions

### 取数留痕

每侧取数时在该工作区将 metric-snapshot 输出另存仓库外，绑定该侧记录、基线、提交和范围。复用工作区文件对象算法，改前另查提交树。否决事后按当前内容补签，因为无法还原当时工作区。

### 核对与回读

读取时枚举同范围目标，逐文件核对对象和模式。保留历史读数，以 usable 单独表示本次能否使用。否决直接改写旧差值，因为旧记录仍有对照价值。

## Risks / Trade-offs

- [清单漏项] → 按工具及生产范围取同类文件，新增、删除或改名均提示重测。
- [快照错配] → 重算记录摘要，对照两侧身份和根提交，链接或冲突不能验证。

## Migration Plan

回滚脚本与说明。旧格式继续回读，另存的快照不改变原始报告。

## 改动估计

cleanup-report.mjs 约 175 行，test_metric_binding.py 约 140 行，cleanup.md 约 3 行，两份 README 各约 22 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
