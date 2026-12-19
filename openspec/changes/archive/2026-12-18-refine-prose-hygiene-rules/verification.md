# Verification

## 改动摘要

- [rules/prose-hygiene.md](../../../rules/prose-hygiene.md)：保留分发、`severity=hint`/`strict`、非作者判别与不自动改写事实说明；补充 5 条写作原则（明确无正则门禁）、3 组事实等价「原句 → 改法」对照、指路 `product-artifact-caution.md`、逐条说明 `KNOWN_RULES` 4 个短名并将反例放进行内代码。
- [tests/test_templates.py](../../../tests/test_templates.py)：新增 `test_prose_hygiene_rule_doc_covers_known_rules_and_passes_self_check`，断言全部 `KNOWN_RULES` 短名在文档中出现，且 `RECOMMENDED_RULES` 自检零命中。

## 检查结果

| 检查项 | 命令 | 结果 |
|---|---|---|
| ruff | `uv run ruff check .` | 通过（`All checks passed!`） |
| 全量测试（首轮） | `uv run pytest` | 812 passed, 1 failed：`test_repo_markdown_cjk_typography[rules/prose-hygiene.md]`（`fw_punct_space` @ 15:59、`→ 「` 多余空格） |
| 修复后受影响测试 | `uv run pytest tests/test_repo_cjk_typography_ci.py tests/test_templates.py tests/test_prose_hygiene.py` | 通过（78 passed in 2.18s） |
| OpenSpec 校验 | `openspec validate refine-prose-hygiene-rules --strict` | 通过（`Change 'refine-prose-hygiene-rules' is valid`） |
| 判断（Jev） | `rulemason judge --change refine-prose-hygiene-rules` | 跳过：沙盒内无权限执行 `rulemason` 可执行文件，未联网调用 Jev |
| 前端 lint | 无前端 | 跳过 |
| 文案检查 | 无界面文案 | 跳过 |

## 备注

- 本次未改 `src/rulemason/prose_hygiene.py`、种子预设与常驻五份规则（不占 10,100 字预算）。
- 未创建 `design.md`，无估计行数对照项。
- 修复 `rules/prose-hygiene.md` 第 15、16 行 `→ 「` 为 `→「` 后，未再重跑全量 813 项 pytest，仅重跑了受影响的 3 份测试文件（78 项全绿）与 `ruff`；如需要可在归档前补充全量复跑。
