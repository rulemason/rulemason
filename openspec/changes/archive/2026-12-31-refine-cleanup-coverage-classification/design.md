# Design

## Context

cleanup-report.mjs 中 queueModule 按扩展名早退，testFile 无法看到 JSON 测试数据。本仓库 tests 范围 49 个文件中有 8 个被当作生产缺口。complexity-report.mjs 的 queueMeter 在 HTML 上直接返回缺测。

## Goals / Non-Goals

保留原排序、历史与待提交路径，提供可核查的分类。范围只涉及清理诊断。

## Decisions

### 分类优先级

生成副本单列。显式生产标记优先，已确认的测试数据和文档资源分列，配置模板保留人工核对。否决按所有非代码扩展名直接跳过，因为会漏掉其他语言生产代码。

### HTML 分流

只在可信前端环境测量明确可识别的内联脚本。外链不读取，脚本类型或边界不明保留缺测。否决把所有网页测为零，因为内联代码可能超标。

## Risks / Trade-offs

- [误报完成] → 用生产覆盖、混合未知语言、测试夹具和配置模板验证。
- [误报零超标] → 用外链、内联、语法错误或不明确的标签验证。

## Migration Plan

旧调用继续使用原字段，新增分类明细。回滚时恢复两份脚本和指引。

## 改动估计

cleanup-report.mjs 约 105 行，complexity-report.mjs 约 90 行，test_cleanup_coverage.py 约 150 行，cleanup.md 约 5 行，两份 README 各约 6 行。proposal、design、tasks、verification.md、verification.json 及规格各约 55 行。
