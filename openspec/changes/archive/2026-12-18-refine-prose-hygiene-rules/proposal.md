# Proposal

## Why

当前 `rules/prose-hygiene.md` 已随 `init`/`update` 分发并被 `AGENTS.md` 引用为「写给人读的文案时阅读」，但正文几乎全是 `result-check` 的触发说明与 `hint`/`strict` 口径，缺乏能直接指导落笔的去套话写作原则与改法对照；同时文档未逐条解释现有 4 个短名含义，也未保证自身反例不触发推荐规则检查。

## What Changes

- **精炼 `rules/prose-hygiene.md`（按需加载层）**：
  - 保留原有 `result-check`、`severity=hint`/`strict`、非作者判别与不自动改写事实的全部说明；与 `product-artifact-caution.md` 重叠的证据边界改为一句指路。
  - 新增「写作原则（人工/AI 自觉，无正则门禁）」5 条与「改法对照（只删泡沫，不增事实）」3 组，覆盖正则查不出的中文套话（绕系动词、假深度尾巴、空泛拔高、连续粗体冒号列表）。
  - 逐条解释 `chatbot_closer`、`signpost_opener`、`not_just_contrast`、`em_dash` 4 个短名含义；所有反例短语放进行内代码，确保文档自身通过推荐规则检查。
- **补充文档与代码一致性测试**：在 `tests/test_templates.py` 校验 `prose_hygiene.KNOWN_RULES` 的每个短名都在 `rules/prose-hygiene.md` 有说明，且该文件经 `prose_hygiene.find_hits`（全部推荐规则）零命中。
- **不做**：不改 `src/rulemason/prose_hygiene.py` 规则集或短语库；不改 `prose-hygiene.*.json` 种子预设；不引入英文/中文禁用大词表；不改 `rules/copy-voice.md`；不做自动改写（`--fix`）或独立洗稿 skill；不增加常驻五份规则字数。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `prose-hygiene`：在现有分发与 `hint`/`strict` 契约之外，补充事前写作原则与事实等价改法对照、短名含义覆盖，以及文档自身对推荐规则零命中的要求。

## Impact

- 影响文件：`rules/prose-hygiene.md`、`tests/test_templates.py`（仅按需规则与测试，不占常驻 10,100 字预算）。
- 接入项目在下次 `rulemason update` 时自动拿到新版 `.rulemason/rules/prose-hygiene.md`；`rulemason result-check` 行为、预设文件与退出码不变。
