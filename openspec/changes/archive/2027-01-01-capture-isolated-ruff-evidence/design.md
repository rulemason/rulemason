# Design

## Context

skills/rulemason/cleanup-report.mjs 第 182 至 256 行已有目标快照和隔离核验。README.md 第 405 行说明如何核验。复用现有格式，手工流程保持可用。

## Goals / Non-Goals

为清理报告增加显式的隔离 Ruff 分侧采集，在仓库外生成兼容原读取入口的记录。

不自动发现或下载工具，不补录基线，不覆盖旧记录，不扩展到其他工具。

## Decisions

### 分侧写入新目录

before 在基线工作区采集，after 核对原始记录后另建完整包。否决直接追加原目录，因为失败会污染可重用基线。

### 固定隔离参数

用户指定绝对路径，按原有限制调用并前后核对。否决从记录读取执行参数，因为证据不能决定执行什么程序。

## Risks / Trade-offs

- [目标漂移] → 前后核对文件、模式、提交及程序，异常不交付快照。
- [手工步骤没有减少] → 两个隔离副本比较输入字段、遗漏、复跑与耗时。

## Migration Plan

先在隔离副本验证，再随常规升级分发。回滚时恢复上一版实现、模板和说明，保留已有记录。

## 改动估计

skills/rulemason/cleanup-report.mjs 约 150 行，tests/test_capture_ruff.py 约 145 行，skills/rulemason/cleanup.md 及中英文 README 各约 18 行。本次 OpenSpec 文档各约 60 行。
