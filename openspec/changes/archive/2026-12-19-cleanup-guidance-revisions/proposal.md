# Proposal

## Why

对标 `moonrules 0.1.3`（存量清理口径补写）核对 `rulemason` 现行 `skills/rulemason/cleanup.md` 后，发现 5 处高价值口径仍缺失：全仓诊断对每个模块都抽样成本过高、查重复命令被权限拒绝后直接空出、清理计划未明确红线/判断时机/状态载体/Python 复杂度目标、恢复时遇到提交变化未明确重测基线、收尾未统一量取整个 lint 范围仍超标的文件。

## What Changes

- **更新 `skills/rulemason/cleanup.md`（不增删章节、保持 ≤70 行、不占常驻五份规则预算）**：
  - 诊断抽样改为只抽队列前 5 个未完成模块，其余标「未抽样」（按不是低处理，且「潜力为低」只合抽过样的）。
  - 查重复（`jscpd` / `pylint`）被权限拒绝时先请用户放行这一条；用户不放行、离线、下载失败或命令失败时才空出。
  - 「修一个模块」计划补充：Python 写明新函数复杂度不超过多少；被两个以上阶段函数读写的状态载体不算多余抽象；对照项目「红线」列出碰到哪几条；判断已启用时计划确认后跑一次 `rulemason judge --direct <文件>`（分步不重跑，计划变了才重跑）。
  - 「恢复」补充：当前提交已变时重测，与最近一次记录对照并另存，以重测数作改前数字。
  - 「主会话复核」补充：碰到红线的在复核后、收尾前做一次只读审查（diff + 红线原文，block 先修好）。
  - 「收尾」补充：不论是否保留全局上限都把整个 lint 范围量一遍列出仍超标文件，并写明改前数字取自笔记哪一份。
- **补充测试**：在 `tests/test_templates.py` 新增 `test_cleanup_guidance_revisions_wording` 钉住新增口径。
- **不做**：不改 CLI、不改常驻五份规则、不改检查点正文、不自带查重复工具、不新增 `verify` 子命令。

## Capabilities

### Modified Capabilities

- `rules-layer-setup`: 补充 `cleanup.md` 在诊断抽样上限、查重复放行、计划红线与判断时机、恢复重测基线与收尾全范围复杂度方面的口径要求。

## Impact

- 影响文件：`skills/rulemason/cleanup.md`、`tests/test_templates.py`。
- 常驻五份规则字数不变；接入项目在下次 `rulemason update` 时同步获得更新后的 `cleanup.md`。
