## Context

src/rulemason/check.py:1394–1428 在全文匹配并逐行覆盖。src/rulemason/init.py:393 生成带标题的命令表。

## Goals / Non-Goals

只核对可见命令表，把目录与表格绑定，保留确定命令并标明歧义。不执行命令，不改项目文件、退出码或下一步。

## Decisions

### 按有效命令表核对 CI

复用围栏与注释过滤，优先处理命令表标题紧邻的表格，兼容单独旧表。同名行合并去重，冲突单列。否决按最后一行覆盖，因为示例会取消检查。

## Risks / Trade-offs

- [表格分隔符与管道混淆] → 保留转义分隔符，无法可靠拆解时提示核对。

## Migration Plan

先用隔离样例验证，再跑全量回归。回滚时恢复本批前的实现、测试和说明，不改接入项目。

## 改动估计

src/rulemason/check.py 约 115 行，tests/test_ci_steps.py 约 80 行，README.md 和 README.en.md 各约 3 行。本变更下方案、设计、规格、任务、验证记录各约 25 行，验证证据约 120 行。
