## ADDED Requirements

### Requirement: 验证报告汇总结论与补跑

验证预设 SHALL 在 JSON 输出 outcome、counts 和 retry，在 Markdown 按失败优先列出范围、各状态数量、改前失败与复跑、补跑和缺口，保留逐项依据。输入错误为 invalid，有明确失败为 failed，完整的纯空比较为 no_changes，缺证或必需项未通过为 incomplete，满足核验条件为 passed。原退出码不变，声明通过数 MUST NOT 包含缺证项。

#### Scenario: 失败不遮盖漏跑
- **WHEN** 复跑失败，同时另一项未执行
- **THEN** 结论为 failed，保留未执行原因与补跑方式

#### Scenario: 比较为空
- **WHEN** 仅有注明原因的空比较，范围和改前记录齐全，必需清单无漏项
- **THEN** 结论为 no_changes，退出码为 1，未计入通过
