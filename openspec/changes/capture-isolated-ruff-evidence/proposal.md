# Proposal

## Why

隔离 Ruff 的两侧证据目前要人工转录版本、清单、退出码与摘要，漏一项就要追查原始输出。

## What Changes

为清理报告增加显式的隔离 Ruff 分侧采集，在仓库外生成兼容原读取入口的记录。

## Non-goals

不自动发现或下载工具，不补录基线，不覆盖旧记录，不扩展到其他工具。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rules-layer-setup`：为清理报告增加显式的隔离 Ruff 分侧采集，在仓库外生成兼容原读取入口的记录。

## Impact

skills/rulemason/cleanup-report.mjs 约 150 行，tests/test_capture_ruff.py 约 145 行，skills/rulemason/cleanup.md 及中英文 README 各约 18 行。
