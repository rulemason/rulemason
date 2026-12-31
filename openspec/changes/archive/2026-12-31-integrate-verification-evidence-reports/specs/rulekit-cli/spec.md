## MODIFIED Requirements

### Requirement: 巡检核对最近归档的检查点记录

`rulemason check` 的「最近归档的检查点记录」SHALL 只核对 `openspec/changes/archive/` 中接入日之后最新一天的全部归档。接入日未知时不按接入日筛选。每项须有 `verification.md`。有同目录 `verification.json` 时 SHALL 用验证预设复核原始输入，要求 tests 和 review 均有通过依据，报告失败、缺口、空比较或无效记录，不以文字覆盖，禁止回显记录或执行命令。仅有文字时核对审查（审查或 review）与测试（测试、test 或明确的全量通过及无跳过计数）。问题须列出 change 名和缺项。无归档写「一致」，只有接入当日或更早的归档写「接入后尚未归档，无记录可查」。本项 MUST NOT 改变退出码与下一步。

#### Scenario: 最近一次归档带完整汇报
- **WHEN** 最新归档的 change 有 `verification.md`，其中写了独立审查两轮的结果与 pytest 的结果
- **THEN** 这一项写「一致」

#### Scenario: 最近一次归档没有汇报
- **WHEN** 最新归档的是 `2026-11-01-migrate-x`，目录里没有 `verification.md`
- **THEN** 这一项列出「2026-11-01-migrate-x：没有 verification.md」，退出码与下一步不变

#### Scenario: 汇报缺审查
- **WHEN** 最新归档的 change 有 `verification.md`，只写了测试结果，没有提到审查
- **THEN** 这一项列出该 change 缺审查记录

#### Scenario: 同一天归档了两个
- **WHEN** 最新的日期下归档了两个 change，其中一个没有 `verification.md`
- **THEN** 只列出缺的那一个；更早日期的归档即使没有汇报也不列出

#### Scenario: 表格写法的汇报
- **WHEN** `verification.md` 没有小节标题，只有一张写着「独立审查第一轮」「测试：44 项通过」的表格
- **THEN** 这一项写「一致」

#### Scenario: 接入后还没归档
- **WHEN** 清单记录接入日期 `2026-11-04`，已归档的 change 都在 `2026-11-03` 及以前，其中最新的没有 `verification.md`
- **THEN** 这一项写「接入后尚未归档，无记录可查」，不列出接入前的归档，退出码与下一步不变

#### Scenario: 接入当天归档的不算
- **WHEN** 清单记录接入日期 `2026-11-04`，有一个 `2026-11-04-x` 的归档没有 `verification.md`，另有一个 `2026-11-06-y` 的归档带完整汇报
- **THEN** 只检查 `2026-11-06-y`，这一项写「一致」

#### Scenario: 同目录有验证原始记录
- **WHEN** 文字写了审查和测试通过，原始记录有失败、缺证或格式错误
- **THEN** 报告对应问题，退出码和下一步不变

#### Scenario: 老记录只写全量结果
- **WHEN** 仅有 Markdown 汇报，含审查及全量通过数量和无跳过说明
- **THEN** 认可记录覆盖并注明文字检查局限
