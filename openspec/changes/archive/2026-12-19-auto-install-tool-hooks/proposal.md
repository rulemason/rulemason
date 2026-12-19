# Proposal

## Why

Phase 1 已交付统一的 `rulemason hook --file <path>` 快检入口，但接入项目仍需用户手写各 AI 工具的 Hook 配置。为让所有接入 `rulemason` 的团队在 `init` / `update` 后自动在写文件时检查语法、排版与文案套话，需要按官方协议自动分发 5 个工具（Claude Code、Cursor、Codex、Antigravity、OpenCode）的薄 Hook 配置。

## What Changes

- **`rulemason hook` 新增 `--stdin` 模式**（与 `--file` 互斥）：直接用标准库 `json` 从 `stdin` 解析各工具的写后 JSON 载荷，提取文件路径（支持 `tool_input.file_path`、`file_path`、`args.file_path`），零 `jq` / shell 依赖、跨平台通用；无法提取路径时静默返回 0。
- **5 工具项目级 Hook 自动合并、检查与卸载**：
  - **Claude Code**：`.claude/settings.json` → `hooks.PostToolUse`（`matcher: "Edit|Write"`）调用 `rulemason hook --stdin`。
  - **Cursor**：`.cursor/hooks.json` → `hooks.afterFileEdit`（`version: 1`）调用 `rulemason hook --stdin`。
  - **Codex**：`.codex/hooks.json` → `hooks.PostToolUse`（`matcher: "apply_patch|write_file"`）调用 `rulemason hook --stdin`；`init`/`update` 输出提示用户首次在 `/hooks` 中信任。
  - **Antigravity**：`.agents/hooks.json` → `rulemason.PostToolUse`（`matcher: "file_write"`，嵌套 `"hooks": [...]`）调用 `rulemason hook --stdin`。
  - **OpenCode**：`.opencode/plugins/rulemason-hook.ts`（监听 `tool.execute.after` 并在文件修改后调用 `rulemason hook --file <path>`）。
- **合并与卸载底线**：只合并带 `rulemason hook` 标识的条目，保留用户原有 Hook 配置；`rulemason remove` 与取消某工具时精确撤回 `rulemason` 条目（文件变空才删）；损坏 JSON 不强写覆盖，改为提示用户处理。
- **不做**：不改各工具的全局用户配置（`~/.claude/`、`~/.cursor/` 等）；不自动绕过 Codex 的 Hook 信任机制；不自动运行全量测试或联网 Jev。

## Capabilities

### Modified Capabilities

- `hook-dispatch`: 新增 `rulemason hook --stdin` 跨平台载荷解析模式。
- `rulekit-cli`: 扩展 `init`、`update`、`remove` 与工具取消逻辑，管理 5 个 AI 工具的项目级薄 Hook 配置（只合并、不覆盖、可卸载）。

## Impact

- 新增模块：`src/rulemason/tool_hooks.py` 与 `tests/test_tool_hooks.py`。
- 修改文件：`src/rulemason/hook.py`、`src/rulemason/cli.py`、`src/rulemason/init.py`、`src/rulemason/remove.py` 与 `tests/test_hook.py`。
- 已接入项目在下次 `rulemason update` 时自动补齐已选工具的项目级 Hook 配置。
