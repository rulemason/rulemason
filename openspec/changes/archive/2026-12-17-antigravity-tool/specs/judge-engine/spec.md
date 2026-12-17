# Spec Delta

## MODIFIED Requirements

### Requirement: L0 enforces 使用工具中立的项目指令

引擎 SHALL 先在项目权威 `AGENTS.md` 中查找 `L0/<标题>`；仅当 `AGENTS.md` 不存在时，迁移期 MUST 回退检查 `CLAUDE.md`。判断结果 MUST NOT 因已选 agent 工具不同而改变。

#### Scenario: 已选工具共用 L0 上层规则

- **WHEN** OpenCode、Claude Code、Cursor、Codex 或 Antigravity 项目的判断规则写 `enforces: L0/Code style`
- **THEN** 引擎在项目 `AGENTS.md` 找到 `## Code style`，不因工具入口不同而误报缺少上层规则
