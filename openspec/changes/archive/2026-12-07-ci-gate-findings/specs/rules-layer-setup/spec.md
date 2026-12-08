# Spec Delta

## MODIFIED Requirements

### Requirement: 已装好的项目只巡检、不改文件

各阶段都已完成的项目，skill SHALL 运行 `rulemason check` 并逐项解读：已选工具入口与生成副本是否缺失或被手改；`.rulemason.yaml` 记录的版本是否落后于已安装版本；`openspec/config.yaml` 的 `rules` 与共享基础版的差异（基础条目缺失或改写才报，追加不报）；ruff 或 ESLint 仍写 `select` 或未继承；判断引擎副本、重复判断规则与重复词表词；CI 缺少的检查与版本不一致。巡检 MUST NOT 修改任何文件，唯一的例外是用户确认了「既有 lint 问题建立基线」或「补齐 CI 工作流」的计划；未选择的工具不得报为缺失。

#### Scenario: 项目甲巡检
- **WHEN** 在已迁移的项目甲运行
- **THEN** 输出各项检查结果；没有差异的项写「一致」，有差异的列出文件与内容；工作区不出现任何改动

#### Scenario: CI 版本落后
- **WHEN** 项目 `.rulemason.yaml` 记录 `0.6.0`（CI 按此版本安装 rulemason），本机安装的是 `0.6.1`
- **THEN** 巡检报告版本落后，建议运行 `rulemason update` 后在项目跑一遍 lint 与测试

#### Scenario: 巡检时确认建立基线
- **WHEN** 巡检列出 ruff 基线计划，用户确认
- **THEN** 只改计划里的 ruff 配置与用户同意自动修复的文件，其余文件不变

#### Scenario: 巡检时确认补齐 CI
- **WHEN** 巡检核对后列出补齐 `.github/workflows/ci.yml` 的计划，用户确认
- **THEN** 只新增或修改计划列出的那一份工作流文件，其余项目文件不变

## ADDED Requirements

### Requirement: 核对并按计划补齐 CI 工作流

在「补项目信息」完成验证后以及「日常巡检」中，skill SHALL 核对项目 CI：读取 `.github/workflows/` 原文与 `AGENTS.md` 命令表比对，指出缺失的检查、只跑局部脚本、`continue-on-error: true` 或末尾强行返回成功，以及钉死版本不一致。给出写入计划前，skill MUST 先在本地跑通命令表的 lint 与测试；未通过时只列问题或引导建立基线，MUST NOT 给出写入计划。本地通过后 SHALL 列出要新增或修改的工作流路径与完整步骤（`rulemason` 版本从 `.rulemason.yaml` 读取），用户确认后只写该工作流文件，并在汇报提醒管理员将对应 job 设为分支保护必过，MUST NOT 代改仓库设置。

#### Scenario: 工作流写了局部命令或吞掉失败
- **WHEN** `.github/workflows/ci.yml` 写了 `pytest scripts/` 或带 `continue-on-error: true`，而命令表测试为 `uv run pytest`
- **THEN** skill 在核对结果中指出该步骤未完整执行命令表测试或失败仍会放行

#### Scenario: 本地检查未通过时不给写入计划
- **WHEN** 项目缺少 CI 检查，且本地运行命令表的 `ruff` 报出未豁免违规
- **THEN** skill 只列出违规或给出建立基线计划，不给出改写工作流的写入计划

#### Scenario: 新项目补项目信息后顺带补齐 CI
- **WHEN** 新接入项目完成命令表确认且本地 lint 与测试均通过，仓库尚无 `.github/workflows/`
- **THEN** skill 询问并列出新建 `.github/workflows/ci.yml` 的完整计划（从 `.rulemason.yaml` 读取版本安装 `rulemason` 并运行命令表的确定性检查与 `rulemason check`），用户确认后写入并提醒将 job 设为分支保护必过
