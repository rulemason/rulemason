## ADDED Requirements

### Requirement: 按记录核验验证证据

`result-check --record` 显式使用 `verification-evidence` 时 SHALL 根据结构化记录生成逐项 Markdown 摘要或 JSON。检查范围、必需清单、五类实际状态、改前失败明细及复跑依据。缺证、存在失败或无实际执行时 MUST NOT 报全部通过。不得执行输入命令、还原旧代码或改变旧预设和日常巡检。

#### Scenario: 未执行与无检查对象区分
- **WHEN** 必需项未执行或差异为空
- **THEN** 显示阻塞原因、缺失的补跑方式或比较范围，不以无对象代替必需检查

#### Scenario: 首因与复跑证据
- **WHEN** 测试先行记录声明五项失败，只提交三条首因，或复跑缺失
- **THEN** 返回非零，明确缺口，重复标识不能凑数

#### Scenario: 输入与兼容性
- **WHEN** 记录完整、证据缺失或结构错误
- **THEN** 分别返回 0、1、2，原有验证走查预设仅检查标题
