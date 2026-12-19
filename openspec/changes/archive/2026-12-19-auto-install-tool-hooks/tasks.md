# Tasks

## 1. 实现 `rulemason hook --stdin`

- [x] 1.1 在 `src/rulemason/hook.py` 新增 `extract_file_path(payload)` 与 `run_stdin(raw)`，在 `src/rulemason/cli.py` 将 `hook` 的 `--file` 与 `--stdin` 改为互斥二选一；在 `tests/test_hook.py` 补测各工具 JSON 载荷与空/坏载荷静默降级并运行 `uv run pytest tests/test_hook.py`

## 2. 实现 5 工具 Hook 合并、检查与卸载

- [x] 2.1 新增 `src/rulemason/tool_hooks.py`：实现 Claude Code / Cursor / Codex / Antigravity 的 JSON 合并与精确撤回（保留用户配置、幂等不重复、损坏 JSON 只提示）、OpenCode `.opencode/plugins/rulemason-hook.ts` 模板生成与未改才删、Codex 信任提示
- [x] 2.2 在 `src/rulemason/init.py` 的 `plan_fill` 与 `plan_removed_entries` 接入 `tool_hooks`，在 `src/rulemason/remove.py` 接入 Hook 卸载
- [x] 2.3 新增 `tests/test_tool_hooks.py` 覆盖 5 工具首次写入、幂等更新、保留用户条目、损坏 JSON 不覆盖、Codex 提示、取消工具与 `remove` 撤回（空文件删除 / 非空保留）；运行 `uv run pytest tests/test_tool_hooks.py` 确认通过

## 3. 验证与收尾

- [x] 3.1 运行 `uv run ruff check .`、`uv run pytest` 与 `openspec validate auto-install-tool-hooks --strict`，确认全绿
- [x] 3.2 写入 `verification.md`，记录验证结果与实际行数对照 `design.md`
