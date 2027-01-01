# Design

## Context

openspec/specs/rules-layer-setup/spec.md 第 770～776 行要求删除后核对文案键。git ls-files 未见可直接验证该场景的多语言资源目录。evaluations/README.md 第 3 行约定使用维护侧隔离对照。

## Goals / Non-Goals

用隔离样例试验按命名空间与键合并语言、排除共享与移动、区分缺证和动态引用。把可靠的核对步骤写入技能。

试验只读显式提供的快照，不接触真实业务仓库，不删除资源，不在缺少真实接入证据时增加通用扫描命令或默认门禁。

## Decisions

### 页面删除后的文案键复核边界

在维护侧用两个快照和明确的语言文件表，限定为逐行调用样例和扁平资源。实际项目须核对调用形式和范围。否决直接从全部资源反查，因为会把无关存量问题带进本次清理。

## Risks / Trade-offs

- [自动扫描遗漏别名和动态调用] → 不支持的形式或缺失语言证据不报零，保留人工复核流程。

## Migration Plan

先验证隔离样例和旧用法，再随常规版本分发。回滚时恢复本批之前的实现和说明，保留用户原始记录。

## 改动估计

evaluations/removed_page_keys.py 约 100 行，evaluations/test_removed_page_keys.py 约 100 行，evaluations/README.md 和技能说明各约 10 行。本次变更文档每份约 40 行。
