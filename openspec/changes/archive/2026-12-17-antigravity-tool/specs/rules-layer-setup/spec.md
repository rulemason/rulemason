# Spec Delta

## MODIFIED Requirements

### Requirement: 每个项目交互选择 agent 工具

工具选择 SHALL 由 `rulemason init` 提供按项目保存的交互式多选，至少支持 OpenCode、Claude Code、Cursor、Codex、Antigravity，记录在 `.rulemason.yaml`。只为已选工具生成和巡检入口；共享规则与 skill 只在 rulemason 仓库编辑，项目内为生成副本。

#### Scenario: 首次选择多个工具

- **WHEN** 用户在 `rulemason init` 中选择 OpenCode 与 Codex
- **THEN** 项目记录这两项选择，只生成两者需要的入口，且两者读取相同的共享规则与 skill 副本

#### Scenario: 后续调整选择

- **WHEN** 用户重跑 `rulemason init --tools` 新增 Cursor 或移除一个工具
- **THEN** 先列出受影响文件并等待确认，只调整对应入口，不覆盖标记块以外的用户内容

#### Scenario: 只选 Antigravity

- **WHEN** 用户在 `rulemason init` 中只选择 Antigravity
- **THEN** 项目记录这一项，生成与 OpenCode、Cursor、Codex 共用的 skill 副本，并经 `AGENTS.md` 读取相同的共享规则
