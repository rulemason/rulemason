# Design

## Context

skills/rulemason/cleanup-report.mjs:1636–1687 按单行分类。对 src/rulemason/cli.py 的 main 执行 references，两个外部命中各有本地定义，pyproject.toml:45 仅列待核实。

## Goals / Non-Goals

公开入口、其他模块本地同名调用分列，补充同文件 JavaScript 独立调用线索。不引入新解析依赖，不执行接入项目源码，不决定删除。

## Decisions

### 区分清理候选的入口、同名和直接调用

沿用固定提交文本，识别简单 Python 入口、模块内同名定义和明确的同文件脚本调用。否决按出现次数推断绑定，因为接口、字符串和实现会引入同名命中。

## Risks / Trade-offs

- [文本无法还原所有作用域] → 模糊命中保留人工核实，以隔离样例与当前提交交叉核对，不自动删除。

## Migration Plan

先在隔离样例和本仓库验证，再随常规版本分发。回滚时恢复本批之前的实现、测试和说明，无数据迁移。

## 改动估计

skills/rulemason/cleanup-report.mjs 约 125 行，tests/test_cleanup_references.py 约 90 行，skills/rulemason/cleanup.md 及双语 README 各约 6 行。本批变更文档每份约 25 行。
