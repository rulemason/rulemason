# Tasks

## 1. 精炼规矩正文与测试校验

- [x] 1.1 按已收敛设计更新 `rules/prose-hygiene.md`：保留原有分发与 `hint`/`strict` 口径、指路 `product-artifact-caution.md`、补齐 5 条写作原则与 3 组事实等价改法对照、逐条解释 `KNOWN_RULES` 的 4 个短名并将反例放入行内代码；完成后用 `rulemason result-check` 或 `pytest` 验证零命中且符合 `cjk-typography.md`
- [x] 1.2 在 `tests/test_templates.py` 新增校验测试：断言 `prose_hygiene.KNOWN_RULES` 每个短名均出现在 `rules/prose-hygiene.md`，且 `prose_hygiene.find_hits` 对 `RECOMMENDED_RULES` 返回空列表；运行 `uv run pytest tests/test_templates.py` 确认通过

## 2. 验证与收尾

- [x] 2.1 运行 `uv run ruff check .`、`uv run pytest` 与 `openspec validate refine-prose-hygiene-rules --strict`，确认全绿且无新增违规
- [x] 2.2 在本 change 的 `verification.md` 记录各项命令结果与说明
