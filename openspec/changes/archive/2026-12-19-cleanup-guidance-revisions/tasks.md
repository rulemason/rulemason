# Tasks

## 1. 补写清理口径与测试

- [x] 1.1 在 `skills/rulemason/cleanup.md` 的既有行中补齐 5 条口径（只抽前 5 个未完成模块并标「未抽样」、查重复被拒先请放行、计划写 Python 目标/状态载体/红线与判断时机、复核后红线只读审查、提交变化重测基线与收尾量取整个 lint 范围），保持全文 ≤70 行且不丢既有断言词
- [x] 1.2 在 `tests/test_templates.py` 新增 `test_cleanup_guidance_revisions_wording` 钉住新增口径

## 2. 验证与收尾

- [x] 2.1 运行 `uv run ruff check .`、`uv run pytest tests/test_templates.py` 与 `openspec validate cleanup-guidance-revisions --strict`，确认全绿
- [x] 2.2 写入 `verification.md` 记录结果
