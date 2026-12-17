# Proposal

## Why

`init` 的工具名单只有 OpenCode、Claude Code、Cursor、Codex。Antigravity 已经从项目根的 `AGENTS.md` 加载规则，并从 `.agents/skills/` 发现 skill，这两处入口现成，只是选不中它。

## What Changes

- `init` 的多选增加 Antigravity，记录名 `antigravity`，与 `openspec init --tools` 接受的名字相同。
- 选中后，skill 副本写入 `.agents/skills/rulemason/`，与 OpenCode、Cursor、Codex 共用同一份。规则仍由 `AGENTS.md` 的路径列表交给会话去读。
- 只取消 Antigravity、且 OpenCode、Cursor 或 Codex 仍被选中时，保留这份 skill。四个都取消时，按现有规则删除未被手改的副本。
- 中英文 README 的支持名单补上 Antigravity。

## Non-goals

- 不做：另写 `GEMINI.md`，或把规则正文抄进 `.agents/rules/`。
- 不做：改 `AGENTS.md` 的引用写法，也不把规则正文嵌进该文件。
- 不做：给 Antigravity 写 `/simplify` 映射。该映射仍只在 Claude Code 的入口。
- 不做：看见项目里已有 `.agents/` 就标注「检测到 Antigravity」。该目录现在表示 Codex。
- 不做：改本机 `~/.gemini` 下的全局配置，也不发版。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `rulekit-cli`：「init 选择工具并记录版本」的多选加上 Antigravity；只选它时生成 `.agents/skills/rulemason/`，不生成 `CLAUDE.md` 与 `opencode.jsonc`。
- `rules-layer-setup`：「每个项目交互选择 agent 工具」的至少支持名单加上 Antigravity。
- `shared-code-style`：「项目在 Code style 标题下引用共享规矩」写明 Antigravity 与 Cursor、Codex 一样通过 `AGENTS.md` 读取。
- `judge-engine`：「L0 enforces 使用工具中立的项目指令」的场景名单加上 Antigravity，引擎行为不变。

## Impact

- 代码：`src/rulemason/shared.py` 的工具名单与 skill 路径，`src/rulemason/check.py` 的 skill 巡检，`src/rulemason/cli.py` 的 `--tools` 帮助。`init.py` 的多选按名单生成，不用改。
- 文档：`README.md`、`README.en.md`。
- 测试：工具选择与 skill 路径的现有断言。
- 已接入项目：未选 Antigravity 时入口不变。补选它只增加共用 skill 目录里已有的那一份（若该目录已因其他工具存在，则不新增文件）。
