# Proposal

## Why

同一变更会多次补测。同一用例再次失败时，汇总文字无法说明每一轮改前失败是否都留有首因与对应的改后复跑依据。

## What Changes

维护侧试验用独立轮次清单核对首因、用例和复跑归属，分列失败次数与独立用例数。

## Non-goals

不改公开预设、分发格式与归档判定，不回填旧记录，不从文字猜测或启动执行器。

## Capabilities

### Modified Capabilities

- `run-result-check`：分轮复核测试先行证据的离线试验。

## Impact

evaluations/verification_rounds.py 约 110 行，evaluations/test_verification_rounds.py 约 115 行，evaluations/README.md 约 18 行。
