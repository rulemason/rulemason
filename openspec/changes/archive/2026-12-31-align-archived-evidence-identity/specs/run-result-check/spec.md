## ADDED Requirements

### Requirement: 归档后仍能核对证据身份

archive-evidence SHALL 优先认原始目录名，只在标准归档路径允许匹配移除一层有效日期前缀的名称。旧归档未记录 change 时须注明局限并核验检查项。活动目录及显式空值不得享受豁免。

#### Scenario: 归档移动
- **WHEN** 原始名称本身带日期或归档时添加日期前缀
- **THEN** 原始证据仍可核验，不反复去除前缀，错放和路径链接被拒绝
