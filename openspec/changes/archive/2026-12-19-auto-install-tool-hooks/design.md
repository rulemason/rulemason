# Design

## Context

- `src/rulemason/shared.py:28`：`TOOL_IDS = ("opencode", "claude", "cursor", "codex", "antigravity")`。
- `src/rulemason/hook.py:72`：已实现 `run(path: Path) -> tuple[str, str, int]`，按后缀路由 `.md`/`.mdx`、`.py`、JS/TS。
- `src/rulemason/init.py:714-725`：`plan_fill` 是 `init` 与 `update` 共用的补齐入口；`plan_removed_entries`（`src/rulemason/init.py:638`）负责取消工具时清理入口。
- `src/rulemason/remove.py:106`：已有按结构清理 OpenCode 配置、删除空文件的既有模式。
- 5 个工具官方项目级写后 Hook 协议（已在 2026-12-19 经官方/公开文档检索核实）：
  - Claude Code：`.claude/settings.json` → `hooks.PostToolUse`（`matcher: "Edit|Write"`）
  - Cursor：`.cursor/hooks.json` → `hooks.afterFileEdit`（`version: 1`）
  - Codex：`.codex/hooks.json` → `hooks.PostToolUse`（`matcher: "apply_patch|write_file"`，首次须在 TUI `/hooks` 中信任）
  - Antigravity：`.agents/hooks.json` → 顶层组名键 `rulemason.PostToolUse`（必须嵌套 `hooks` 数组）
  - OpenCode：`.opencode/plugins/rulemason-hook.ts`（`tool.execute.after` 插件）

## Goals / Non-Goals

- Goals：零 `jq` / shell 依赖跨平台跑通 5 个工具；合并写入不丢用户自有 Hook；`remove` / 取消工具干净撤回。
- Non-Goals：不改用户主目录全局配置；不绕过 Codex 信任提示；不把 Hook 配置塞进 `COPIED_SHARED` 强制覆盖。

## Decisions

1. **`rulemason hook --stdin` 统一解析 JSON 载荷**
   - 否决：在各工具 JSON 里写 `jq -r '.tool_input.file_path' | xargs ...`——Windows/精简容器无 `jq`，且 shell 转义易出错。
   - 否决：为 4 个工具各写 4 个脚本——重复维护。
2. **新增独立模块 `src/rulemason/tool_hooks.py` 封装 5 工具 JSON 合并与卸载**
   - 否决：全部塞进 `init.py`（已 1007 行，`init.py:725`）——控制复杂度，保持 `init.py` / `remove.py` 只加几行接线。
3. **JSON 合并以固定命令串 `rulemason hook --stdin` 作为 `rulemason` 管理标识**
   - 否决：额外写自定义注释/元数据字段——部分工具对未知字段做严格校验或直接拒绝加载。
4. **损坏 JSON 不强写覆盖，只写入 `plan.notes` 提示用户**
   - 否决：覆盖重写——会销毁用户已有配置。
5. **Codex 在 `init` / `update` 时追加一次信任提示**
   - 否决：试图自动写入 Codex 信任状态——违反安全边界与宿主约定。

## Risks / Trade-offs

- [不同工具未来改写 tool 名或 payload 字段名] → 对策：`extract_file_path` 兼容 `tool_input.file_path`、`file_path`、`args.file_path`、`path`，缺失时静默退出 0，不打断编辑流程。
- [老项目存量 `.py`/`.js` 未建基线导致写后 Hook 报错过多] → 对策：文档与提示说明可先通过 `/rulemason` 建立 ruff / ESLint 基线。
- [用户手改了 `rulemason-hook.ts`] → 对策：取消 OpenCode 或 `remove` 时仅在内容与模板一致时删除，否则保留并提示。

## Migration Plan

- 上线顺序：合并发版后，已接入项目运行 `rulemason update`（先看计划再写入）即自动合并所选工具的 Hook 配置。
- 回滚方式：运行 `rulemason remove` 可撤回 `rulemason` 添加的 Hook 条目与插件文件，保留用户自有条目。

## Estimated Files

- 修改 `src/rulemason/hook.py`（约 +35 行，`extract_file_path` 与 `run_stdin`）
- 修改 `src/rulemason/cli.py`（约 +12 行，`--file`/`--stdin` 互斥）
- 新增 `src/rulemason/tool_hooks.py`（约 +160 行，5 工具合并/卸载计划）
- 修改 `src/rulemason/init.py`（约 +15 行，接入 `plan_fill` 与 `plan_removed_entries`）
- 修改 `src/rulemason/remove.py`（约 +10 行，接入 Hook 卸载）
- 修改 `tests/test_hook.py`（约 +45 行，`--stdin` 载荷解析测试）
- 新增 `tests/test_tool_hooks.py`（约 +160 行，5 工具合并/保留用户条目/损坏 JSON/卸载测试）
