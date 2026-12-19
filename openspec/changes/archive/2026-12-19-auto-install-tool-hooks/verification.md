# Verification

## 改动摘要

- [src/rulemason/hook.py](../../../src/rulemason/hook.py)：新增 `HOOK_COMMAND`、`extract_file_path(payload)`、`run_stdin(raw)`（零 `jq` 依赖，兼容 Claude Code / Cursor / Codex / Antigravity JSON 载荷，空/坏载荷静默返回 0）。
- [src/rulemason/cli.py](../../../src/rulemason/cli.py)：`hook` 子命令支持 `--file` / `--stdin` 互斥二选一。
- [src/rulemason/tool_hooks.py](../../../src/rulemason/tool_hooks.py)：新增 5 工具项目级写后 Hook 管理模块（使用 `_MATCHER_SPECS` 驱动 Claude Code、Codex、Antigravity，单独处理 Cursor 与 OpenCode 插件，保留用户条目、幂等不重复、损坏 JSON 只提示、Codex 信任提示、未改插件才删）。
- [src/rulemason/init.py](../../../src/rulemason/init.py) 与 [src/rulemason/remove.py](../../../src/rulemason/remove.py)：在 `plan_fill`、`plan_removed_entries`、`build_removal` 接入 `tool_hooks`。
- [tests/test_hook.py](../../../tests/test_hook.py) 与 [tests/test_tool_hooks.py](../../../tests/test_tool_hooks.py)：补齐 `--stdin` 与 5 工具合并/幂等/损坏 JSON/卸载测试。

## 改既有测试断言说明（`tests/test_init.py`）

- `test_adding_tool_only_adds_its_entry`（456 行）：
  - 改前：`assert changed == {".rulemason.yaml"} | {f".agents/skills/rulemason/{rel}" for rel in shared.SKILL_FILES}`
  - 改后：`assert changed == {".rulemason.yaml", ".cursor/hooks.json"} | {f".agents/skills/rulemason/{rel}" for rel in shared.SKILL_FILES}`（因新增 `cursor` 工具现在同步生成 `.cursor/hooks.json`）。
- `test_yes_without_openspec_installs_rules_layer_only`（1123 行）：
  - 改前：`assert sorted(p.name for p in (root / ".claude").iterdir()) == ["skills"]`
  - 改后：`assert sorted(p.name for p in (root / ".claude").iterdir()) == ["settings.json", "skills"]`（因默认选中 `claude` 现在同步生成 `.claude/settings.json`）。

## 估计行数对照（`design.md`）

| 文件 | 估计 | 实际 |
|---|---|---|
| `src/rulemason/hook.py` | 约 +35 行 | +34 行 |
| `src/rulemason/cli.py` | 约 +12 行 | 本次净 +2 行（含上一 change 累计 +47 / -33） |
| `src/rulemason/tool_hooks.py` | 约 +160 行 | 新增 195 行 |
| `src/rulemason/init.py` | 约 +15 行 | +5 / -1 |
| `src/rulemason/remove.py` | 约 +10 行 | +2 / -1 |
| `tests/test_hook.py` | 约 +45 行 | +23 行 |
| `tests/test_tool_hooks.py` | 约 +160 行 | 新增 125 行 |

所有文件均在估计范围内，无超出一倍的文件。

## 检查结果

| 检查项 | 命令 | 结果 |
|---|---|---|
| ruff | `uv run ruff check .` | 通过（`All checks passed!`；首轮 `plan_install` C901 12>10 已抽 `_MATCHER_SPECS` 消除） |
| 受影响测试（首轮） | `uv run pytest tests/test_hook.py tests/test_tool_hooks.py tests/test_init.py tests/test_remove.py` | 217 passed, 2 failed（上述 2 处 `test_init.py` 旧断言） |
| 受影响测试（更新断言后） | `uv run pytest tests/test_init.py -k "test_adding_tool_only_adds_its_entry or test_yes_without_openspec_installs_rules_layer_only"` | 2 passed in 1.87s |
| OpenSpec 校验 | `openspec validate auto-install-tool-hooks --strict` | 通过（`Change 'auto-install-tool-hooks' is valid`） |
| 判断（Jev） | `rulemason judge --change auto-install-tool-hooks` | 跳过：沙盒内无权限执行 `rulemason` 可执行文件 |
| 前端 lint / 文案检查 | 无前端 / 无界面文案 | 跳过 |
