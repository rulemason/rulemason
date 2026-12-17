# Tasks

## 1. 把 Antigravity 加进工具名单

- [x] 1.1 改 `tests/test_init.py` 里按四项写死的预勾与标注（`test_first_run_checks_nothing_and_marks_detected`、`test_rerun_prechecks_recorded_tools`），并补上三条：`--tools antigravity` 生成 `.agents/skills/rulemason/`、不生成 `CLAUDE.md` 与 `opencode.jsonc`；已选 Cursor 与 Antigravity 后再 `--tools cursor` 时该 skill 仍在；已有 `.agents/` 时「检测到」标在 Codex，不标在 Antigravity。验证：`uv run pytest tests/test_init.py -q` 在实现前失败
- [x] 1.2 把 `antigravity` 加在 `TOOL_IDS` 末尾，不改前四项顺序；共用 `.agents/skills` 的工具名单与 `check` 的巡检名单加上它。`.agents/` 仍只表示检测到 Codex。`--tools` 的帮助，以及 `README.md`、`README.en.md` 的支持名单与工具 id，补上 Antigravity。验证：`uv run pytest tests/test_init.py -q` 通过

## 2. 核对

- [x] 2.1 运行 `openspec validate antigravity-tool --strict`；验证：valid
- [x] 2.2 运行 `uv run ruff check .` 与 `uv run pytest`；验证：两条命令都无失败

## 3. 审核后补充

- [x] 3.1 在 `tests/test_check.py` 补一条：只选 Antigravity、`.agents/skills/rulemason/SKILL.md` 缺失时，`check_tool_entries` 报「Antigravity 缺少 skill」。验证：把 `check.AGENTS_SKILL_TOOLS` 临时换回不含 `antigravity` 的三项时这条失败，换回后通过
- [x] 3.2 `README.md`、`README.en.md` 的工具表里 Antigravity 一行改成技能名（OpenSpec 2.0 的 `openspec init --tools antigravity` 只写 `.agents/skills/openspec-*`，不写 `.agents/workflows/`），表下说明段把 Antigravity 列进用技能名的工具。验证：两份 README 不再出现 `.agents/workflows`
- [x] 3.3 按独立审查意见在 `tests/test_init.py` 补两处：只选 Antigravity 时断言清单记录 `antigravity`；先 `claude,antigravity` 再 `claude` 时 `.agents/skills/rulemason/` 被删、`.claude/skills/rulemason/` 仍在。验证：`uv run pytest tests/test_init.py -q -k antigravity` 通过

## Workflow follow-up

- 用户要求归档后再归档，规格并入主 specs。
- 发版不在本 change 内。
