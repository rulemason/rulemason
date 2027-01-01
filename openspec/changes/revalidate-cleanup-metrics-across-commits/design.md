# Design

## Context

cleanup-report.mjs 的 checkMetricSide 碰到 head 不符就中断，无法同时说明文件或输入变化。普通记录缺少隔离执行依据。

## Goals / Non-Goals

解释原始证据失效范围。仅对显式验证过的隔离 Ruff 做有限复用，不替代提交检查。

## Decisions

### 分开核对提交与文件

逐侧收集元数据、增删、内容和模式差异。否决先按提交返回，因为会掩盖后续编辑。

### 显式指定可信 Ruff

两侧采集时用命令行给出的可信程序复核版本和固定隔离参数的原始输出，记录程序摘要及参数。复查只核对摘要和参数，不执行证据中的命令。否决仅相信自填配置，因为不能排除外部配置变化。

### 限制提交关系

改前仍须在基线，改后原提交须位于固定基线到当前提交的历史中，全部目标相符才可复用。否决仅按文件内容放行，因为不能排除分叉和起点错误。

## Risks / Trade-offs

- [工具不可信] → 仅用户显式提供可信程序绝对路径时采集运行证明，每次限时 10 秒。
- [缺少依赖依据] → 旧数据、查重和前端的提交变化仍须重测。

## Migration Plan

回滚时撤回显式核验入口和复用判断，恢复原有严格提交要求。

## 改动估计

cleanup-report.mjs 约 215 行，test_metric_revalidation.py 约 190 行，cleanup.md 约 4 行，双语 README 各约 18 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
