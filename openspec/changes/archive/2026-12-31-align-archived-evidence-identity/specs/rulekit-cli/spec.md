## ADDED Requirements

### Requirement: 归档巡检与单份记录归属一致

巡检 SHALL 核对结构化归档证据归属，列出错放和必需项缺口，不泄漏原始内容，不改变退出码与下一步。

#### Scenario: 混合归档
- **WHEN** 同日有旧记录、正常归档和其他变更的证据
- **THEN** 提示历史局限，单列错放记录，不以 Markdown 掩盖问题
