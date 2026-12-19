# Verification

## 改动摘要

- [skills/rulemason/cleanup.md](../../../skills/rulemason/cleanup.md)：保持 61 行（≤70 行上限），补齐诊断前 5 个未完成模块抽样与「未抽样」、查重复被权限拒绝先请放行、计划阶段 Python 复杂度目标 / 状态载体例外 / 红线对照 / `rulemason judge --direct` 时机、恢复阶段提交变化后重测基线、复核后红线只读审查、收尾全范围复量并注明改前数字出处；保留全部既有断言原文（含「补测」「实测超标个数与最高值」）。
- [tests/test_templates.py](../../../tests/test_templates.py)：新增 `test_cleanup_guidance_revisions_wording`。

## 检查结果

| 检查项 | 命令 | 结果 |
|---|---|---|
| ruff | `uv run ruff check .` | 通过（`All checks passed!`） |
| 模板与排版测试 | `uv run pytest tests/test_templates.py tests/test_repo_cjk_typography_ci.py` | 通过（56 passed in 1.14s） |
| OpenSpec 校验 | `openspec validate cleanup-guidance-revisions --strict` | 通过（`Change 'cleanup-guidance-revisions' is valid`） |
| 判断（Jev） | `rulemason judge --change cleanup-guidance-revisions` | 跳过：沙盒内无权限执行 `rulemason` 可执行文件 |
| 前端 lint / 文案检查 | 无前端 / 无界面文案 | 跳过 |

## 备注

- 同轮一并完成的 `0.1.5` 直接改动（不改行为，未起 change）：
  - `src/rulemason/result_check.py`：去重 `_text_body` / `_hit_payload` / `_max_hits`（净减 59 行）。
  - `src/rulemason/judge/judge.py`：`extract_i18n` 缺失标记时改为可读退出提示（附 `tests/judge/test_engine.py` 参数化单测）。
  - `tests/test_product_artifact.py`：`test_wheel_and_sdist_include_resources` 缺 `uv` 时跳过。
  - 验证：`uv run ruff check .` 通过；`uv run pytest tests/test_result_check.py tests/test_cjk_typography.py tests/test_prose_hygiene.py tests/judge/test_engine.py tests/test_product_artifact.py` 通过（194 passed in 8.51s）。
