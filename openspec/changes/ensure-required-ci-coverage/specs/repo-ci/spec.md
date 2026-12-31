## ADDED Requirements

### Requirement: 仓库验证必需执行 ESLint 探针

PR、main 的 test 以及发布 build SHALL 在相同的固定环境实际运行 ESLint 覆盖探针并显示测试通过、失败及跳过信息。缺少 Node、ESLint 或版本不符 MUST 使必需验证失败。本地未指定必需模式时缺依赖可明确跳过，不自动安装。

#### Scenario: 环境完整
- **WHEN** 工作流准备好指定工具
- **THEN** 实际运行探针，保留现有检查名称与上传顺序

#### Scenario: 工具缺失或版本不符
- **WHEN** 必需模式找不到 Node、ESLint 或加载了不同版本
- **THEN** 检查失败并指明原因

#### Scenario: 本地可选
- **WHEN** 本地缺少依赖且未指定必需模式
- **THEN** 仅跳过对应探针并显示补跑提示
