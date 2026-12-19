## ADDED Requirements

### Requirement: 存量清理补齐抽样上限、放行、红线与重测口径
`skills/rulemason/cleanup.md` SHALL 写明：诊断抽样只抽队列前 5 个未完成模块（其余标「未抽样」，按不是低处理且不并入「潜力为低」汇总）；查重复被权限拒绝时先请用户放行这一条；计划阶段写明 Python 新函数复杂度目标、状态载体不算多余抽象、碰到哪些红线，并在判断已启用时于计划确认后跑一次 `rulemason judge --direct <文件>`（分步不重跑）；碰到红线的在复核后收尾前做一次只读审查；当前提交已变时重测基线并另存；收尾量取整个 lint 范围仍超标的文件并写明改前数字出处。

#### Scenario: 诊断抽样与查重复放行
- **WHEN** 检查 `skills/rulemason/cleanup.md` 的诊断说明
- **THEN** 写明只抽队列前 5 个未完成模块、其余标「未抽样」，以及查重复被权限拒绝时先请用户放行这一条

#### Scenario: 计划红线、判断、状态载体、重测与全局复量
- **WHEN** 检查 `skills/rulemason/cleanup.md` 的修一个模块、恢复、复核与收尾说明
- **THEN** 包含 Python 复杂度目标、状态载体例外、红线对照与只读审查、`rulemason judge --direct` 时机、提交变化后重测基线及收尾量取整个 lint 范围
