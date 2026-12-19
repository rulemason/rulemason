## ADDED Requirements

### Requirement: init 与 update 按所选工具合并项目级 Hook
`init` 与 `update` SHALL 为已选工具生成或合并项目级写后 Hook 配置（Claude Code: `.claude/settings.json`；Cursor: `.cursor/hooks.json`；Codex: `.codex/hooks.json`；Antigravity: `.agents/hooks.json`；OpenCode: `.opencode/plugins/rulemason-hook.ts`）。合并时 MUST 保留用户已有条目且幂等不重复添加；现有 JSON 损坏时 MUST 保留原文件并写入提示。选中 Codex 时 MUST 提示用户首次在 `/hooks` 中信任项目 Hook。

#### Scenario: 保留用户已有 Claude Code Hook
- **WHEN** `.claude/settings.json` 已有用户自定义的 `PreToolUse` 或其他 `PostToolUse` Hook 后运行 `rulemason init --tools claude --yes`
- **THEN** 原有条目原样保留，仅新增一条 `rulemason hook --stdin` 条目，再次运行不重复

#### Scenario: 损坏 JSON 不覆盖
- **WHEN** `.cursor/hooks.json` 内容为非法 JSON 后运行 `rulemason update`
- **THEN** 文件不被覆盖，计划 notes 中列出可读提示

#### Scenario: Antigravity 嵌套 hooks 数组
- **WHEN** 为选中 `antigravity` 的项目生成 `.agents/hooks.json`
- **THEN** `rulemason.PostToolUse` 项包含 `matcher` 与嵌套 `hooks` 数组，命令为 `rulemason hook --stdin`

### Requirement: remove 与取消工具干净撤回 rulemason Hook
卸载（`rulemason remove`）或取消某工具时，SHALL 精确移除由 `rulemason` 管理的 Hook 条目（命令为 `rulemason hook --stdin`）。若移除后 JSON 配置为空则删除文件，否则保留用户其余配置。OpenCode 插件文件仅在内容与模板完全一致时删除，否则保留并提示。

#### Scenario: 撤回后保留用户 Hook
- **WHEN** `.claude/settings.json` 同时含用户 Hook 与 `rulemason` Hook，执行 `rulemason remove --yes`
- **THEN** 仅移除 `rulemason` 条目，用户 Hook 原样保留

#### Scenario: 仅含 rulemason Hook 时删除文件
- **WHEN** `.cursor/hooks.json` 仅含 `rulemason` Hook，执行 `rulemason remove --yes`
- **THEN** 删除 `.cursor/hooks.json`
