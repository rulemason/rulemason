# Design

## Context

cleanup.md 第 31 行指定 jscpd 和 Pylint 的版本与参数。受控样例的原生 JSON 表明前者给出重复对及行数，后者按 R0801 记录分组，不能混作同一单位。

## Goals / Non-Goals

核对两份独立留存的查重结果，不证明外部工具实际执行，不写清单或源码。

## Decisions

### 复用现有入口

由 cleanup-report.mjs duplicates 读取仓库外 comparison.json 和两份原始 JSON，复用路径、重键与测试分类检查。否决新建命令和自动执行，因为报告只需要离线复算。

### 比较口径

固定版本和阈值，按文件与配置上下文核对，原始计数与摘要矛盾保留缺口。仅对可比实测值报告改后减改前，人工发现单列。否决统一换算成重复对，因为 Pylint 提供分组而非成对命中。

## Risks / Trade-offs

- [漏测报零] → 要求非空生产清单与明确完成状态，核对退出码、记录和工具摘要。
- [错误归属] → 排除测试、生成副本和模糊文件映射，工具参数变化不比较。

## Migration Plan

可选入口不改变已有调用。回滚时还原脚本和说明。

## 改动估计

cleanup-report.mjs 约 230 行，test_cleanup_duplication.py 约 200 行，cleanup.md 约 4 行，两份 README 各约 35 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
