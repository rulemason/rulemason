# Proposal

## Why

页面删除后资源可能仍有共享调用，一次全文搜索也会把定义或动态键误作使用证据。

## What Changes

用隔离样例试验按命名空间与键合并语言、排除共享与移动、区分缺证和动态引用。把可靠的核对步骤写入技能。

## Non-goals

试验只读显式提供的快照，不接触真实业务仓库，不删除资源，不在缺少真实接入证据时增加通用扫描命令或默认门禁。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：页面删除后的文案键复核边界。

## Impact

evaluations/removed_page_keys.py 约 100 行，evaluations/test_removed_page_keys.py 约 100 行，evaluations/README.md 和技能说明各约 10 行。
