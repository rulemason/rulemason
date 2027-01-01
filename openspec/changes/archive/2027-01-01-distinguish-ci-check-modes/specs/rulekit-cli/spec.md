## ADDED Requirements

### Requirement: 区分 CI 查询、检查与范围变化

巡检 SHALL 将 Ruff 和 rulemason check 的纯查询排除在检查之外。额外选择规则、路径排除或未知配置不能直接证明全量。保留只读、退出码、下一步以及独立的失败处理提示。

#### Scenario: 查询
- **WHEN** 步骤仅打印帮助、文件或配置
- **THEN** 报告缺少相应检查

#### Scenario: 范围变化
- **WHEN** Ruff 相比命令表另选规则或排除路径
- **THEN** 提示无法确认，另有完整检查可补足

#### Scenario: 展示和失败
- **WHEN** 仅修改展示格式、使用 JSON 或允许 Ruff 失败
- **THEN** 保留覆盖判定，允许失败单列提示
