## ADDED Requirements

### Requirement: 识别 CI 管道和简单失败回退

巡检 SHALL 区分已配置的检查和失败处理风险。简单管道按可见的工作流、任务、步骤及直接设置识别 pipefail，无法判断时提示核实。直接回退到打印消息 SHALL 单列失败处理提示。MUST NOT 回显命令参数或环境值，不改退出码和下一步。

#### Scenario: 管道设置
- **WHEN** 上游为必需检查，末端为 cat 或 tee
- **THEN** 明确关闭时提示失败风险，开启时不报该风险，动态 shell 提醒核实

#### Scenario: 简单兜底
- **WHEN** 检查失败后打印消息或显式退出 1
- **THEN** 提示前者，后者不误报。引号内的管道不作运算符
