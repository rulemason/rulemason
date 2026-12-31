# Design

## Context

单模块只允许修改本模块，原流程在复核时才查清单外文件（`skills/rulemason/cleanup.md:47`、第 57 行）。

## Goals / Non-Goals

把证据和范围判断移到用户选择建议之前。不自动扩大清理范围，不自动删除文案键，不引入新的静态分析依赖。

## Decisions

### 沿用按需加载的清理流程

在既有计划中区分实现、调用与导出。否决按名字出现次数判死，动态分派、注册和内部调用都会造成误判。关联资源只报告。

## Risks / Trade-offs

- [删除求值改变副作用或丢失语言资源] → 标明求值顺序及异常，按删除前的键核对实际调用。

## Migration Plan

先在隔离接入项目验证，再随常规更新分发。回滚时恢复上一版 skill 并重新同步副本。

## 改动估计

修改 `skills/rulemason/cleanup.md` 约 10 行，`tests/test_templates.py` 约 20 行。
