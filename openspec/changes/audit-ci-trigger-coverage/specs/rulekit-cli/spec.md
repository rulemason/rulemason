## ADDED Requirements

### Requirement: 按触发范围核对 CI 并提示失败处理

巡检 SHALL 分开核对不同事件、明确分支与标签。同范围允许合并，复杂过滤无法判断时给出不确定提示。步骤或任务允许失败、直接的失败回退与 Ruff 忽略退出状态 SHALL 独立提示来源和范围，不将已配置的命令列为缺失。保持只读、退出码和下一步。

#### Scenario: 不同分支
- **WHEN** 两个 PR 工作流分别只在 main 检查 Ruff、在 dev 测试
- **THEN** 分别列出另一项缺口，目标相同可合并

#### Scenario: 过滤与动态条件
- **WHEN** 不同文件路径条件或复杂表达式无法证明覆盖
- **THEN** 提示无法确认，不互相补齐

#### Scenario: 失败被忽略
- **WHEN** 检查有 continue-on-error、失败后执行 true 或 Ruff 使用 --exit-zero
- **THEN** 单列文件、范围、任务或步骤与原因，不声称实际合并结果
