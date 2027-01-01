# Proposal

## Why

官网新能力的归档在文件移动后才因用途占位而中止，原预检只核对任务和验证证据。

## What Changes

归档前逐项检查首次创建的能力用途，在写规格时给出提示。

## Non-goals

不改现有主规格用途，不替代严格校验，不自动归档。

## Capabilities

### New Capabilities

### Modified Capabilities

- `rulekit-cli`：归档前逐项检查首次创建的能力用途，在写规格时给出提示。

## Impact

src/rulemason/check.py 约 120 行，src/rulemason/cli.py 约 3 行，tests/test_archive_preflight.py 约 95 行，openspec/config.yaml 和 openspec-base/artifact-rules.yaml 各约 2 行，README.md 和 README.en.md 各约 4 行。
