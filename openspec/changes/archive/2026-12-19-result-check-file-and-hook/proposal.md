# Proposal

## Why

当前 `rulemason result-check` 只接受 `--record <json>`，导致 Git Hook、CI 与各 AI 工具的写后 Hook 想检查 Markdown 的中文排版和文案套话时，必须先写胶水脚本把文件包成 JSON。同时缺少统一的 `rulemason hook --file <path>` 调度入口，后续适配 Claude Code、Cursor、Codex、Antigravity、OpenCode 时会把路由逻辑重复 5 份。

## What Changes

- **`rulemason result-check` 新增 `--file <path>`**（与 `--record` 二选一）：直接读取 UTF-8 纯文本/Markdown 文件构造检查记录，复用现有 `cjk_typography`、`prose_hygiene`、`pattern` 等检查项、`--preset` / `--requirements`、`--json` 与退出码契约。
- **新增子命令 `rulemason hook --file <path>`**：作为所有 AI 工具与 Git Hook 共用的单文件快检入口，按后缀自动路由：
  - `.md` / `.mdx`：运行确定性 `cjk_typography`（`strict`）与 `prose_hygiene` 推荐三短名（默认 `hint`），输出可读摘要；
  - `.py`：在项目安装了 `ruff` 且存在配置文件时调用 `ruff check <file>`，缺工具时降级为跳过（不报错卡死）；
  - `.js` / `.jsx` / `.ts` / `.tsx` / `.mjs`：在项目可用 `eslint` 时调用 `eslint <file>`，缺工具时降级为跳过；
  - 其他后缀或不存在的路径：静默跳过或返回清晰用法错误，不跑全量测试、不联网调用 Jev。
- **不做**：本 change 不在 `init` / `update` / `remove` 中自动写入 5 个 AI 工具的 Hook 配置文件（留待逐一核实各工具官方 Hook 协议后由 Phase 2 独立 change 完成）；不引入 `--fix` 自动改写文件；不改变既有 `--record` 语义、`rulemason check` 退出码或种子预设文件。

## Capabilities

### New Capabilities

- `hook-dispatch`: 提供跨工具共用的单文件写后快检入口 `rulemason hook --file <path>`，按文件类型路由确定性检查并在缺失外部 linter 时安全降级。

### Modified Capabilities

- `run-result-check`: 扩展 `result-check` CLI 支持 `--file <path>` 与 `--record <json>` 二选一输入模式，直接检查文本/Markdown 文件内容。

## Impact

- 影响文件：新增 `src/rulemason/hook.py` 与 `tests/test_hook.py`；修改 `src/rulemason/cli.py`、`src/rulemason/result_check.py` 与 `tests/test_result_check.py`。
- 既有 `result-check --record`、`rulemason check`、`init`、`update` 行为与退出码完全不变。
