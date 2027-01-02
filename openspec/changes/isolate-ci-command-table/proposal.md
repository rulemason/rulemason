## Why

示例表中的跳过行会盖掉实际测试要求，导致缺项不再可见。

## What Changes

只核对可见命令表，把目录与表格绑定，保留确定命令并标明歧义。

## Non-goals

不执行命令，不改项目文件、退出码或下一步。

## Capabilities

### Modified Capabilities

- `rulekit-cli`：按有效命令表核对 CI。

## Impact

src/rulemason/check.py 等文件。无需迁移项目配置。
