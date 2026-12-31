## ADDED Requirements

### Requirement: 归档验证证据预设

`archive-evidence` SHALL 在通用证据核验上要求 change 与变更目录相符，tests、review 均为必需并有通过依据。保留失败优先及 0、1、2 退出码。

#### Scenario: 共同缩小清单
- **WHEN** 清单和结果一起删除审查，或改用其他变更的记录
- **THEN** 归档验收不通过，通用核验仍只看调用方清单

#### Scenario: 缺证与复跑失败
- **WHEN** 改前复跑失败且漏报测试
- **THEN** 先报告失败，并保留测试缺口
