# Spec Delta

## MODIFIED Requirements

### Requirement: init 选择工具并记录版本

`init` SHALL 提供 OpenCode、Claude Code、Cursor、Codex、Antigravity 的多选：终端里用上下键（或 j / k）移动、空格勾选、回车确认、`a` 全选，一个都没选时回车 MUST 提示「至少选一个」；第一次接入默认全不勾，项目里已有某个工具的目录时只在该项旁标注「检测到」；已有 `.agents/` 时 MUST NOT 给 Antigravity 标注「检测到」。清单已记录工具时预勾记录的工具。标准输入不是终端或平台不支持读单键时 SHALL 退回输入编号的方式。传 `--tools` 时 MUST NOT 提问。选择与 rulemason 版本 SHALL 写入 `.rulemason.yaml`。只为已选工具生成入口；取消某个工具时 SHALL 删除它的入口：skill 副本、`CLAUDE.md` 的 `rulemason:claude` 块（删后文件为空则删除文件）、内容与生成时相同的 `opencode.jsonc`；无法安全删除的 MUST 只报告。

#### Scenario: 非交互选择

- **WHEN** 运行 `rulemason init --tools claude,codex --yes`
- **THEN** 不出现任何提问，`.rulemason.yaml` 记录 `claude`、`codex` 与当前 rulemason 版本

#### Scenario: 第一次用空格勾选

- **WHEN** 项目有 `.claude/` 目录、尚未接入，用户在终端运行 `rulemason init`，按下移、空格、回车
- **THEN** 列表初始一个都没勾，Claude Code 一项旁标注「检测到」；最终只选中用户勾的那一项

#### Scenario: 重跑时预勾已记录的工具

- **WHEN** 清单记录了 `claude`、`codex`，用户在终端运行 `rulemason init` 直接回车
- **THEN** 两项预先勾选，回车后工具选择不变

#### Scenario: 追加工具

- **WHEN** 已接入 Claude Code 的项目再运行 `rulemason init --tools claude,cursor`
- **THEN** 只新增 Cursor 需要的入口，Claude Code 的入口保持不变

#### Scenario: 取消 Claude Code

- **WHEN** 已接入 Claude Code 与 Codex 的项目运行 `rulemason init --tools codex --yes`，`CLAUDE.md` 在 `rulemason:claude` 块外还有项目自己的一段说明
- **THEN** `.claude/skills/rulemason/` 被删除，`CLAUDE.md` 只删去 `rulemason:claude` 块，项目自己的那段说明逐字保留

#### Scenario: 只选 Antigravity

- **WHEN** 尚未接入的项目运行 `rulemason init --tools antigravity --yes`
- **THEN** `.rulemason.yaml` 记录 `antigravity`，生成 `.agents/skills/rulemason/`，不生成 `CLAUDE.md` 与 `opencode.jsonc`

#### Scenario: 取消 Antigravity 且 Cursor 仍在

- **WHEN** 已选 Cursor 与 Antigravity 的项目运行 `rulemason init --tools cursor --yes`
- **THEN** `.agents/skills/rulemason/` 仍在

#### Scenario: 已有 .agents 目录

- **WHEN** 尚未接入、已有 `.agents/` 的项目在终端运行 `rulemason init`
- **THEN** Codex 一项旁标注「检测到」，Antigravity 一项旁没有这个标注
