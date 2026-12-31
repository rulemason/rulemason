## ADDED Requirements

### Requirement: 归档问题诊断边界

归档问题对照 MUST NOT 代替规定的严格校验、自动执行归档或巡检。归档后严格校验失败 SHALL 立即停止，历史问题不例外。

#### Scenario: 仅有旧问题
- **WHEN** 在隔离副本确认只有原有告警且严格校验仍然失败
- **THEN** 报告数量并保留停止条件，不继续巡检或重新归档
