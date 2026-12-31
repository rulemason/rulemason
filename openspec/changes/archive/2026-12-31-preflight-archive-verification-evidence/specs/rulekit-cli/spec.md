## ADDED Requirements

### Requirement: 归档前整批只读检查

`rulemason archive-check --preflight <名称…>` SHALL 在移动前逐个核对本地活动变更的任务、verification.md 和可选 verification.json，全部满足才返回零。无 JSON 仅核对文字并提示局限，存在异常 JSON 不得退回文字。不得修改文件、执行记录命令或回显原始证据。

#### Scenario: 批量预检
- **WHEN** 至少一项任务不完整、证据异常或目录越界
- **THEN** 列出各项状态并非零退出，不移动任何变更

#### Scenario: 新旧记录并存
- **WHEN** 一项只有写明审查和测试的汇报，另一项结构化记录完整
- **THEN** 预检通过，明确文字核验局限，保留后续严格校验
