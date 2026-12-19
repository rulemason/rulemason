# prose-hygiene Specification

## Purpose

面向人读文案的可选卫生规矩与分发约定：推荐短名默认用于提示模式、不单独阻断 CI；破折号仅高级可选；明确非作者判别、不自动改写事实。

## Requirements

### Requirement: 文案卫生规矩自动分发
本仓库 SHALL 提供 `rules/prose-hygiene.md`，经 `init`/`update` 必复制到接入项目。正文 MUST 写明推荐短名 `chatbot_closer`、`signpost_opener`、`not_just_contrast`；`em_dash` 为高级可选且默认关闭；默认 `severity=hint` 只提示不单独阻断；`strict` 由用户显式选择。MUST 声明非作者判别，MUST NOT 要求自动改写事实。

#### Scenario: update 后可读
- **WHEN** 已接入项目运行 `rulemason update`
- **THEN** `.rulemason/rules/prose-hygiene.md` 存在且含推荐短名与 hint/strict 说明

### Requirement: 写作原则与事实等价改法对照
`rules/prose-hygiene.md` SHALL 写明面向人读正文的去套话写作原则与极短「原句 → 改法」对照，且 MUST 明确这些原则为人工/AI 自觉指导、无正则门禁。对照示例 MUST 只删套话不增事实，不得编造原句未提供的数据或指标；直接输出正文，不得要求附带自检或审计段落。与 `product-artifact-caution.md` 重叠的证据边界 MUST 以指路代替重复。

#### Scenario: 原则覆盖正则难查的套话
- **WHEN** 阅读 `rules/prose-hygiene.md` 的写作原则与改法对照
- **THEN** 内容覆盖铺垫与拔高、绕系动词、假深度尾巴与无必要粗体冒号列表，且明确标为无正则门禁

#### Scenario: 改法对照不编造事实
- **WHEN** 检查改法对照中每组「原句 → 改法」
- **THEN** 改写结果未引入原句不存在的数字、指标或额外事实，并指路 `product-artifact-caution.md` 处理证据边界

### Requirement: 短名文档完整且反例不误触发
`rules/prose-hygiene.md` SHALL 逐条解释 `prose_hygiene.KNOWN_RULES` 中的全部短名（含 3 个推荐短名与可选的 `em_dash`），且 MUST NOT 列出 `KNOWN_RULES` 之外的伪短名。文件中出现的所有反例短语 MUST 放在行内代码或配对的 disable/enable 注释中，确保该文件自身通过全部推荐规则的确定性检查。

#### Scenario: 全部短名有说明
- **WHEN** 运行模板测试校验 `rules/prose-hygiene.md` 与 `prose_hygiene.KNOWN_RULES`
- **THEN** `KNOWN_RULES` 中的每个短名都在 `rules/prose-hygiene.md` 中出现并附带含义说明

#### Scenario: 规则文件自身零命中
- **WHEN** 对 `rules/prose-hygiene.md` 全文运行 `prose_hygiene.find_hits(text, list(RECOMMENDED_RULES))`
- **THEN** 返回空列表（零命中）
