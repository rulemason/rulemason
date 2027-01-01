# Design

## Context

openspec/changes/archive/2027-01-01-match-ci-test-scope/verification.md:9–19 分三次记下改前失败。src/rulemason/verification_evidence.py:96–118 只核对声明清单。

## Goals / Non-Goals

维护侧试验用独立轮次清单核对首因、用例和复跑归属，分列失败次数与独立用例数。不改公开预设、分发格式与归档判定，不回填旧记录，不从文字猜测或启动执行器。

## Decisions

### 分轮复核测试先行证据的离线试验

以独立声明的轮次和数量为基准，按轮次、用例和运行编号核对复跑记录。否决直接扩大正式预设，因为旧记录没有完整运行标识，无法安全推导。

## Risks / Trade-offs

- [复用其他轮次的通过结果] → 同时匹配轮次、运行与用例，重号、缺证和复跑失败分别报告。

## Migration Plan

先以隔离样例回归，再核对仓库实际记录。回滚时恢复本批前的实现、测试和说明，项目记录无需迁移。

## 改动估计

evaluations/verification_rounds.py 约 110 行，evaluations/test_verification_rounds.py 约 115 行，evaluations/README.md 约 18 行。本变更下 proposal.md、design.md、tasks.md、规格增量、verification.md 各约 25 行，verification.json 约 150 行。
