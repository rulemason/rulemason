## MODIFIED Requirements

### Requirement: 归档自查后直接并入主规格

归档一个 change 时，AI SHALL 先自查：tasks 全部完成、`verification.md` 存在；通过后运行 `openspec archive <name> --yes` 把规格增量并入主规格，再运行 `openspec validate --specs --strict`。MUST NOT 就「是否同步主规格」询问用户。仅当前一步成功时 SHALL 进入下一步。自查不过、归档失败或校验失败时 SHALL 立即停止后续步骤，用一两句话说明原因与可选做法，不自行跳过。

#### Scenario: 正常归档
- **WHEN** 一个 change 的 tasks 全部完成、已有 `verification.md`
- **THEN** AI 运行 `openspec archive <name> --yes` 与 `openspec validate --specs --strict`，汇报归档位置与校验结果，过程中不问是否同步

#### Scenario: 合并后校验失败
- **WHEN** 归档后 `openspec validate --specs --strict` 报某条 requirement 正文超过 500 字
- **THEN** AI 不运行 `rulemason check`，说明变更已移动、主规格已合并，指出是哪条 requirement、为什么不合格，给出改法，等用户决定或按用户已授权的范围修正

#### Scenario: 授权修正后的重验
- **WHEN** 归档已成功，第一次严格校验失败后用户授权修正主规格
- **THEN** AI 修正后从严格校验恢复，不重复归档，重验失败仍停止，重验成功才巡检一次并按原条件转述提示

#### Scenario: 还有未完成的任务
- **WHEN** 要归档的 change 还有 2 条任务没勾
- **THEN** AI 不归档，说明还差哪两条

#### Scenario: 归档命令失败
- **WHEN** 归档命令以非零状态退出
- **THEN** AI 核对并报告当前文件状态和失败原因，不运行严格校验或巡检

### Requirement: 归档后提示一次启用判断

归档流程中，AI SHALL 仅在归档和主规格严格校验均成功后运行 `rulemason check`；报告第一行之后有启用判断的提示时，AI SHALL 在汇报末尾原样转述一次。提示何时出现、写什么由 `check` 决定（见 `rulekit-cli`「check 在判断条件刚满足时提示启用」），检查点正文 MUST NOT 另写这些条件。AI MUST NOT 代为配置 key 或启用判断；`check` 没有给出提示时 MUST NOT 自己提示。

#### Scenario: 第 3 个归档且没有 key
- **WHEN** 项目归档第 3 个 change，没有 `openspec/judgments.yaml`，本机未配置 key
- **THEN** 汇报末尾有一句配置 key 的提示与申请地址，附判断覆盖范围

#### Scenario: 接入后第一次归档且已有 key
- **WHEN** 接入时已归档 60 个 change，接入后归档第 1 个，没有 `openspec/judgments.yaml`，本机已有 key
- **THEN** 汇报末尾提示在 AI 工具中运行 `/rulemason` 并说明要启用判断，附判断覆盖范围

#### Scenario: 之后的归档
- **WHEN** 同一项目接入后归档第 2 个 change，仍未启用判断
- **THEN** 汇报不再提示

#### Scenario: 判断已启用
- **WHEN** 项目有 `openspec/judgments.yaml`，接入后归档第 1 个 change
- **THEN** 汇报不提示
