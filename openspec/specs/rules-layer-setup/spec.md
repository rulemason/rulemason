# rules-layer-setup Specification

## Purpose
规定 `/rulemason` skill 在任一项目根目录运行时如何识别项目、判断已装到哪一层、补上下一层，以及对已装好的项目只做巡检，使新项目接入共享规则不再照手册手抄，已接入项目能发现自己与共享版本的差距。

## Requirements

### Requirement: skill 只住本仓库，任何项目可用

skill 的说明与模板 SHALL 只在本仓库 `skills/rulemason/` 编辑，skill ID 为 `rulemason`。项目里的 skill 是由 `rulemason init` 或 `rulemason update` 生成到已选工具发现路径的副本，随项目提交；副本 MUST NOT 被手工修改，`rulemason check` SHALL 报告与记录校验值不符的副本。

#### Scenario: 修改 skill
- **WHEN** skill 的某一步需要调整
- **THEN** 只改本仓库 `skills/rulemason/`，发布新版本后各项目运行 `rulemason update` 即用上新版本

#### Scenario: 副本被手改
- **WHEN** 有人直接修改了项目 `.claude/skills/rulemason/SKILL.md`
- **THEN** `rulemason check` 报告该文件与记录不符，`rulemason update` 将其恢复

### Requirement: 先识别项目再做事

每次运行 SHALL 先运行 `rulemason check --json`，按 `next.code` 决定这次做什么。除存量清理外，SHALL 把其中的 `text`（报告全文）原样放进汇报。存量清理的展示见「清理时只展示巡检变化」。项目没有 `.rulemason.yaml` 时，skill MUST 停下，提示先运行 `rulemason init`，不写任何文件；`.rulekit.yaml` 不再被识别，有它的项目同样按没有清单处理。需要替用户运行 `rulemason init` 时，SHALL 先运行 `rulemason init --plan` 把计划给用户看，用户同意后再运行。本机没有 `rulemason` 命令时 MUST 给出安装命令并停下。

#### Scenario: 纯 Python 项目
- **WHEN** 在已运行过 `rulemason init` 的项目丙根目录运行 `/rulemason`，且这次不是存量清理
- **THEN** 汇报原样包含 `rulemason check` 的识别表：Python（两个子目录）、无前端构建、有 openspec、已归档 change 数、无 CI、未提交改动数、已选工具及各层状态

#### Scenario: 没有 openspec
- **WHEN** 在没有 `openspec/` 与 `.rulemason.yaml` 的目录运行 `/rulemason`
- **THEN** 提示先运行 `rulemason init`（它会询问是否代为运行 `openspec init`），skill 不写任何文件

#### Scenario: 尚未 init 的项目
- **WHEN** 在有 `openspec/` 但没有 `.rulemason.yaml` 的项目运行 `/rulemason`
- **THEN** 只输出识别结果与「先运行 rulemason init」，不写任何文件

#### Scenario: 尚未迁移的 rulekit 项目
- **WHEN** 在只有 `.rulekit.yaml` 的项目运行 `/rulemason`
- **THEN** 与尚未 init 的项目相同：只输出识别结果与「先运行 rulemason init」，不提迁移，不写任何文件

#### Scenario: 本机没装 rulekit
- **WHEN** 在已接入项目运行 `/rulemason`，但 `rulemason` 命令不存在
- **THEN** 给出 `uv tool install` 安装命令并停下

#### Scenario: 用户请 AI 代为接入
- **WHEN** `next.code` 为 `init`，用户说「帮我接入」
- **THEN** skill 先运行 `rulemason init --plan` 给用户看计划，用户同意后再运行 `rulemason init --tools <所选> --yes`

### Requirement: 按安装状态而非归档数决定下一步

skill SHALL 按「补项目信息 → 日常巡检」的顺序找出第一个未完成的阶段，每次运行只做这一个阶段；用户要做存量清理时除外，见「cleanup 参数先诊断、确认后再修」。接入共享规则由 `rulemason init` 完成，不由 skill 写入。「整理判断规则」与「启用判断」是可选功能：用户提出要启用判断时才做，归档数只决定能否启用。做之前 MUST 列出将新增与修改的文件，等用户确认后才写。

#### Scenario: 历史多但未接入
- **WHEN** 项目已归档 5 个 change，但没有 `.rulemason.yaml`
- **THEN** skill 提示先运行 `rulemason init`，不进入整理判断规则或启用判断

#### Scenario: 刚完成 init
- **WHEN** 项目刚运行完 `rulemason init`，`AGENTS.md` 的项目简介与红线仍是待补状态
- **THEN** 本次只补项目简介、红线与命令表确认，不进入整理判断规则或启用判断

#### Scenario: 用户未确认
- **WHEN** skill 列出将改动的文件后用户没有同意
- **THEN** 不写任何文件，汇报停在识别与计划

#### Scenario: 用户要启用判断
- **WHEN** 项目信息已补完、已归档 4 个 change，用户说要启用判断
- **THEN** skill 先整理候选判断规则，用户确认后再启用判断

#### Scenario: 项目信息未补完时要求清理
- **WHEN** `next.code` 为 `fill_project_info`，用户要求做存量清理
- **THEN** 本次进入清理，不补项目简介与红线

### Requirement: 阶段一接入代码规矩与 gates

阶段一的文件写入 SHALL 由 `rulemason init` 完成（见 `rulekit-cli` 规格）。skill 在 init 之后 SHALL 补项目专属内容：核对并修正 init 预填的项目简介（仍是占位时按 README 与代码写）、经用户确认的红线（init 写的「暂无」也要问用户一次）、对自动识别命令表的确认或修正；`rulemason init` 报告无法安全合并的 `openspec/specs/workflow-gates/spec.md` 也由 skill 合并。skill MUST NOT 修改 rulemason 标记块内的内容，也 MUST NOT 有专门处理旧名的步骤。此时判断层未启用，命令表中判断与文案检查写明「可选，未启用」。补完时判断条件已满足的，SHALL 在汇报末尾问一次下一步是否整理判断规则，并说明判断审 OpenSpec 方案、界面文案与直接改动的说明。

#### Scenario: Python 项目没有 ruff 配置
- **WHEN** 项目有 Python 代码但没有任何 ruff 配置
- **THEN** `rulemason init` 新建一份只含 `extend` 与按需豁免的配置；运行 ruff 后把报出的问题列进汇报，按「既有 lint 问题建立基线」给出基线计划，未经用户确认不修代码

#### Scenario: 命令表待确认
- **WHEN** 命令表带有「自动识别，请确认」标注
- **THEN** skill 向用户展示识别出的命令，按用户确认或修改后的内容写入并去掉标注

#### Scenario: 已有 config.yaml context
- **WHEN** 项目 `openspec/config.yaml` 已有 `context` 段
- **THEN** skill 从中提红线候选，不改动 `context` 本身

#### Scenario: 迁移后处理旧名残留
- **WHEN** 项目的命令表仍写着 `jev-judge --change <name>`，`.gitignore` 放行 `!.claude/skills/rulekit/`
- **THEN** `rulemason check` 不报告这两处，skill 不主动修改；用户要求时按普通的项目文件改动处理

#### Scenario: 简介已由 init 预填
- **WHEN** `AGENTS.md` 的简介是 init 从 README 取的两句话，红线为「暂无」
- **THEN** skill 把简介念给用户核对，只在用户要改时改；红线仍从 README 与 `context` 找候选问一次，没有就保留「暂无」

#### Scenario: 补完时判断条件已满足
- **WHEN** 项目已归档 60 个 change、本机已有 key、没有 `openspec/judgments.yaml`，接入后还没归档过 change，补项目信息完成
- **THEN** 汇报末尾问一次「下一步要不要整理判断规则」，说明判断审 OpenSpec 方案、界面文案与直接改动的说明，并照实说明接入后还没起过 change、方案与文案的判断暂时用不上，直接改动的判断仍会用到；本次不进入整理

### Requirement: 阶段一同步项目工作流规格

项目 `openspec/specs/workflow-gates/spec.md` SHALL 声明 apply 后自动精简与独立只读代码审查，并引用 `.rulemason/rules/workflow-gates.md`。文件不存在时由 `rulemason init` 按模板创建；文件已存在但缺少该 requirement 时由 skill 合并，MUST NOT 复制共享检查点正文，MUST 保留现有项目 requirements 与 scenarios，已有等价 requirement 时 MUST NOT 重复添加。写入 MUST 纳入文件计划并在用户确认后进行；无法安全合并时 MUST 停止并报告。

#### Scenario: 新项目尚无 workflow-gates 规格
- **WHEN** 首次运行 `rulemason init`，项目没有 `openspec/specs/workflow-gates/spec.md`
- **THEN** init 文件计划列出新建该规格，确认后创建，并引用 `.rulemason/rules/workflow-gates.md`

#### Scenario: 项目已有 workflow-gates 规格
- **WHEN** 项目已有该规格且含项目自有 requirements，但没有自动精简/审查 requirement
- **THEN** init 不修改该文件；skill 只合并缺少的 requirement，保留其余内容

#### Scenario: 已完整接入项目运行巡检
- **WHEN** 项目所有接入阶段已完成，rulemason 只执行只读巡检
- **THEN** 不自动修改 `openspec/specs/workflow-gates/spec.md`

### Requirement: 红线由人确认，skill 不代写

skill 提出的红线与判断规则候选 SHALL 注明出处（项目 README、`openspec/config.yaml` 的 `context`、某个已归档方案，或「rulemason 常见红线」及触发它的文件），写入项目通用指令入口或 `judgments.yaml` 前 MUST 逐条请用户确认或改写；用户没有确认的候选 MUST NOT 写入。

#### Scenario: 从 context 提候选
- **WHEN** 项目丙的 `config.yaml` context 写着「无注册/登录/UGC」
- **THEN** skill 把它列为红线候选，等用户确认后才写进项目指令

#### Scenario: 常见红线也要确认
- **WHEN** skill 按项目里的迁移目录提出「线上数据库只读」，用户没有回复
- **THEN** 这一条不写入，红线一节保持原样

### Requirement: 阶段二整理候选判断规则

阶段一完成、判断层未装时，SHALL 读已归档 change 的 proposal 与 design，整理反复出现、且能指回已写下规矩的问题，作为候选判断规则列在汇报里（规则 id、要问的一句话、enforces 指向哪条规矩、出现在哪几个 change）。已归档不足 3 个时 MUST 说明还不能装判断层，并在汇报里写明还差几个。

#### Scenario: 归档不足
- **WHEN** 项目只归档了 2 个 change
- **THEN** 汇报写明「判断层需至少 3 个已归档 change 作测试用例，还差 1 个」，不生成 `judgments.yaml`

### Requirement: 阶段三安装判断层

已归档至少 3 个 change、且用户确认了至少一条项目判断规则时，SHALL 产出：只含用户确认规则的 `openspec/judgments.yaml`（通用三条由引擎自带，不写入）；`openspec/judge.yaml`（项目有界面文案才写 `copy` 段）；`tests/judge_cases.yaml` 骨架；命令表的判断与文案检查改为 `rulemason judge --change <name>` 与 `rulemason judge --copy`。三份文件的模板 SHALL 用 `rulemason judge --template <名称>` 从安装包取得。项目不在 git 仓库时 MUST 说明判断层需要 git 并停在本阶段。缺 `rulemason` 命令时 MUST 给出安装步骤；没有 key（`~/.config/rulemason/env` 与旧位置 `~/.config/jev-judge/env` 都没有）时 SHALL 提示用户在终端运行 `rulemason key`，MUST NOT 代填 key。

#### Scenario: 没有 key
- **WHEN** 本机既没有 `~/.config/rulemason/env` 也没有 `~/.config/jev-judge/env`
- **THEN** 汇报提示在终端运行 `rulemason key`，判断层文件照常生成，`rulemason judge` 以人工模式运行验证

#### Scenario: 项目没有 git
- **WHEN** 归档已满 3 个，但项目目录不是 git 仓库
- **THEN** skill 说明判断层需要 git（文案检查要与主分支比较），不生成判断层文件

#### Scenario: 从安装包取模板
- **WHEN** skill 生成 `openspec/judgments.yaml`
- **THEN** 以 `rulemason judge --template judgments` 的输出为起点，项目里没有模板副本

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

### Requirement: 不提交、不碰用户未提交的改动

`rulemason init`、`rulemason update` 与 skill 都 MUST NOT 执行 git 提交或推送。工作区有用户未提交改动时，只新增、修改或删除本次文件计划中的文件，汇报末尾列出改了哪些文件，由用户或 gates 决定如何提交。

#### Scenario: 项目丙有 28 个未提交改动
- **WHEN** 在有 28 个未提交改动的项目丙运行 `rulemason init`
- **THEN** 只写文件计划中的文件，其余 28 个文件保持原样，汇报列出本次改动的文件

### Requirement: 每次运行以汇报结束

`rulemason init` 与 skill 每次运行 SHALL 以一份汇报结束，包含识别结果、已选择工具、本次阶段或巡检结果、验证命令与结果、改动文件清单、未触碰的用户改动及下一步建议。

#### Scenario: 阶段一完成
- **WHEN** `rulemason init` 写完
- **THEN** 汇报包含 `rulemason check` 的结果、改动文件清单，最后一行提示在 AI 工具中运行 `/rulemason` 补项目专属内容

### Requirement: 每个项目交互选择 agent 工具

工具选择 SHALL 由 `rulemason init` 提供按项目保存的交互式多选，至少支持 OpenCode、Claude Code、Cursor、Codex、Antigravity，记录在 `.rulemason.yaml`。只为已选工具生成和巡检入口；共享规则与 skill 只在 rulemason 仓库编辑，项目内为生成副本。

#### Scenario: 首次选择多个工具

- **WHEN** 用户在 `rulemason init` 中选择 OpenCode 与 Codex
- **THEN** 项目记录这两项选择，只生成两者需要的入口，且两者读取相同的共享规则与 skill 副本

#### Scenario: 后续调整选择

- **WHEN** 用户重跑 `rulemason init --tools` 新增 Cursor 或移除一个工具
- **THEN** 先列出受影响文件并等待确认，只调整对应入口，不覆盖标记块以外的用户内容

#### Scenario: 只选 Antigravity

- **WHEN** 用户在 `rulemason init` 中只选择 Antigravity
- **THEN** 项目记录这一项，生成与 OpenCode、Cursor、Codex 共用的 skill 副本，并经 `AGENTS.md` 读取相同的共享规则

### Requirement: 既有 lint 问题建立基线

补项目信息或日常巡检时，命令表的 ruff 报出问题，skill SHALL 按规则代码统计，给出基线计划，用户确认后照做：可安全自动修复的 `I001`、`F401`（排除 `__init__.py`）给出 `ruff check --fix` 命令与预计数量，确认后才运行；依赖里有 `fastapi` 或 `typer` 时在项目 ruff 配置声明 `extend-immutable-calls`；脚本与命令行入口目录的 `T201` 写进 `per-file-ignores`；其余按文件写进 `per-file-ignores`，原因写「接入前遗留，改到该文件时清掉」。完成后 ruff SHALL 通过。MUST NOT 用 `# noqa`，MUST NOT 改动计划以外的代码。

#### Scenario: 大量既有问题
- **WHEN** 补项目信息时命令表的 ruff 报出 2886 个问题：I001 与 F401 约 1100 个，B008 874 个且依赖里有 `fastapi`，T201 318 个且大多在 `scripts/` 下，其余约 600 个
- **THEN** skill 列出四类各自的数量与做法，以及要写入 ruff 配置的段落原文，等用户确认；确认后照做，再运行 ruff 通过，汇报写明修复前后的问题数

#### Scenario: 用户不同意自动修复
- **WHEN** 用户确认了基线计划，但不同意运行 `ruff check --fix`
- **THEN** I001 与 F401 也按文件写进「接入前遗留」豁免，代码一行不改，ruff 通过

#### Scenario: 没有既有问题
- **WHEN** 命令表的 ruff 没有报出问题
- **THEN** 汇报写「ruff 通过，无需建立基线」，不改 ruff 配置

#### Scenario: 已接入项目在日常巡检时补基线
- **WHEN** 项目信息已补完，日常巡检时命令表的 ruff 报出既有问题
- **THEN** 巡检照常解读 check 结果，并列出基线计划；用户确认后才写入，未确认时不改任何文件

### Requirement: 按项目实际情况提出常见红线候选

补项目信息问红线时，skill SHALL 在 README 与 `context` 的候选之外，按项目里实际存在的东西提出常见红线候选：有数据库访问（ORM、迁移目录、数据库连接配置）时提「线上数据库只读，迁移与改数据由人执行」；有部署脚本或 CI 发布流程时提「不代为发布到生产，发布由人触发」；有区分生产环境的配置（如 `.env.production`、`config/production.*`）时提「生产凭据只给人用，AI 会话不使用生产写权限」。出处写「rulemason 常见红线」并附触发它的文件；项目没有对应的东西时 MUST NOT 提出该条。

#### Scenario: 有数据库与部署的后端
- **WHEN** 项目有 `alembic/` 迁移目录和 `.github/workflows/deploy.yml`，README 与 `context` 都没写红线
- **THEN** skill 提出「线上数据库只读」「不代为发布到生产」两条候选，出处分别写「rulemason 常见红线（alembic/）」与「rulemason 常见红线（.github/workflows/deploy.yml）」，逐条请用户确认、改写或删除

#### Scenario: 纯工具库
- **WHEN** 项目是一个没有数据库访问、没有部署流程的命令行工具库
- **THEN** skill 不提出任何常见红线候选，仍按原来的方式问用户一句有没有红线

#### Scenario: 用户删掉候选
- **WHEN** 用户说这个项目没有线上数据库，不需要第一条
- **THEN** 该条不写入，红线一节只写用户确认的条目

### Requirement: 补齐计划改动的文件随升级一起提交

skill 解读 `rulemason update` 或其试运行结果时 SHALL 说明：补齐计划写进项目文件（如 `openspec/config.yaml` 追加的基础条目、新建的 ruff 配置）的内容来自 rulemason 基础配置，属于这次升级，提交升级时 SHALL 与副本、`.rulemason.yaml` 一起提交；MUST NOT 把它们说成项目自己加的规则。

#### Scenario: 升级后整理提交
- **WHEN** 升级后工作区有 `.rulemason/` 副本、`.rulemason.yaml` 与 `openspec/config.yaml` 多出的一条 design 基础条目，skill 汇报巡检结果
- **THEN** 汇报把 `openspec/config.yaml` 与副本一起列为「升级产出，提交时一起带上」，并说明这一行来自 rulemason 基础版；skill 自己不提交

#### Scenario: 无关改动仍不碰
- **WHEN** 同一工作区里还有用户自己改的 `AGENTS.md` 命令表
- **THEN** skill 不把它算进升级提交，列在「没碰的东西」里

### Requirement: 既有 ESLint 问题建立基线

补项目信息或日常巡检时，命令表的前端 lint 报出基础规则的问题，或配置里仍是旧口径的全局放宽，skill SHALL 在该命令后加 `--format json` 统计，按文件与规则列出数量，给出基线计划，用户确认后照做：在项目 ESLint 配置里按文件追加条目，只放开该文件实际违反的基础规则，复杂度写该文件报出的最大值，条目上方注释「接入前遗留，改到该文件时清掉」，按路径排序；新文件与未列出的文件按基础规则检查。MUST NOT 整条关闭基础规则、MUST NOT 把全局复杂度上限提到最大值、MUST NOT 另写「只查改动文件」的命令、MUST NOT 在代码里写 `eslint-disable`。项目写明长期原因的放宽 SHALL 列给用户确认是否保留，不自动删除。完成后基础规则的报错 SHALL 清零；没有基础规则问题时汇报「基础规则没有报错，无需建立 ESLint 基线」。多个前端目录各自处理。

#### Scenario: 大量既有问题
- **WHEN** 接入时前端 lint 报出 151 个 error，分布在 40 个文件
- **THEN** skill 列出按文件与规则的统计、将写进 ESLint 配置的条目原文（条目多时列前 20 行与总数），用户确认后写入，基础规则的报错清零，汇报写明写入的条目数

#### Scenario: 没有既有问题
- **WHEN** 前端 lint 没有报出基础规则的问题，配置里也没有旧口径的全局放宽
- **THEN** 汇报写「基础规则没有报错，无需建立 ESLint 基线」，不改 ESLint 配置

#### Scenario: 已按旧口径设了全局上限
- **WHEN** 项目 ESLint 配置里把 `complexity` 全局改成了 205，并整条关掉了 `no-nested-ternary`
- **THEN** skill 在巡检里指出这两处，给出改成按文件条目的计划：恢复全局上限 15 与规则，把当前实际超出的文件各写一条，用户确认后改

### Requirement: 存量清理按固定流程做

修一个模块或一批同类违规时，skill SHALL 按顺序做：规划（按模块分组，同一文件只属一组；范围是单个模块时只含该模块的文件；多组都要用的辅助函数先规划成共用模块，MUST NOT 为缩小改动面要求「不新建文件」）→ 先存改前证据（清单文件与要跑的范围内都没有未提交改动时直接在当前工作区跑指标；范围内有其他未提交改动，或动手之后才要补取时，在改前提交的临时 worktree 上跑；MUST NOT 经 stdin 交改前代码）→ 给每组同一份代理指令 → 中断后先用 `git diff` 核对再继续 → 主会话复核 → 收尾。动手前 MUST 列出分组、计划与要落地的建议，等用户确认。修模块前 SHALL 通读该模块的文件，由用户选择落地哪些软建议。诊断的只读代理最多 5 个，改文件的代理最多 3 个；没有子代理时串行。这是用户提出时才做的可选功能。skill 不提交，收尾说明提交信息写成 `refactor(cleanup): <模块>`。

#### Scenario: 清理嵌套三元
- **WHEN** 用户让 AI 清掉前端 300 多处嵌套三元
- **THEN** skill 先列出按模块的分组（每组几个文件）、要先建的共用模块与改前要存的指标，等用户确认后才动手

#### Scenario: 改前证据
- **WHEN** 要记录改前的 lint 与复杂度数字，项目的 ESLint 配置带类型检查
- **THEN** 动手前在当前工作区跑统计（清单文件与要跑的范围内都没有未提交改动），不把改前代码经 stdin 交给 ESLint

#### Scenario: 动手后才补取改前数字
- **WHEN** 几组已经改了一半，才发现要多盯一个指标的改前数字
- **THEN** 在改前提交的临时 worktree 里跑统计，不在当前工作区取

#### Scenario: 被用量上限打断
- **WHEN** 并行的几组里有 3 组中途停下
- **THEN** 主会话先用 `git diff` 核对这几组哪些文件已经改完，只把没改完的交出去继续，不重做已完成的部分

#### Scenario: 几组都要同一个辅助函数
- **WHEN** 规划时发现 5 个组都要一个「取过期时间」的辅助函数
- **THEN** 先在一处建好这个函数，代理指令写明复用它，不让每组各写一份

#### Scenario: 只修一个模块
- **WHEN** 用户指定只清理某一个模块
- **THEN** 分组与改动只含该模块的文件，其他模块不改

#### Scenario: 用户只同意一部分建议
- **WHEN** 通读后列出 4 条软建议，用户只同意其中 2 条
- **THEN** 只落地这 2 条，其余不改

#### Scenario: 没有子代理
- **WHEN** 所用工具不能派子代理
- **THEN** 各组串行做，不并行

#### Scenario: 模块很多
- **WHEN** 仓库有 8 个模块要抽样诊断
- **THEN** 同时进行的只读代理不超过 5 个

### Requirement: 补项目信息时确认先走 OpenSpec 的区域

补项目信息时，skill SHALL 按项目里实际存在的东西提「先走 OpenSpec 的区域」候选：有迁移目录或数据库连接配置时提数据库迁移与改数据，有部署脚本或发布流程时提部署，有鉴权、登录或权限代码时提鉴权，有表单或数据存储时提表单与数据存储；每条注明触发它的文件或目录。候选逐条请用户确认、改写或删除，确认的写在 `AGENTS.md`「红线（不可违反）」一节下的一行「先走 OpenSpec 的区域：…」；用户说没有就写「暂无」。日常巡检发现没有这一行时 SHALL 提一句可以补。

#### Scenario: 有迁移目录与部署脚本
- **WHEN** 项目有 `migrations/` 与 `scripts/deploy.sh`
- **THEN** skill 提出「数据库迁移（`migrations/`）」「部署（`scripts/deploy.sh`）」两条候选并注明出处，用户确认后写进红线一节下

#### Scenario: 用户说都不需要
- **WHEN** 用户把候选都删掉
- **THEN** 写「先走 OpenSpec 的区域：暂无」

### Requirement: 启用判断时问红线规则是否也判直接改动

启用判断时，用户确认的每条红线规则（`enforces` 指向红线一节），skill SHALL 再问一次是否也用在直接改动上；确认的 SHALL 另写一条 `target: direct` 的规则：问题改为「这次改动：<违规的那件事>」，id 加 `direct-` 前缀，block 阈值起始为 0。原有 `target: design` 的规则 MUST NOT 改动。

#### Scenario: 一条红线也用于直接改动
- **WHEN** 用户确认 `design-no-second-submission-entry`，并同意也用在直接改动上
- **THEN** `judgments.yaml` 多一条 `direct-no-second-submission-entry`，`target: direct`，问题为「这次改动：新增商务咨询表单以外的数据提交入口……」，block 阈值 0；原规则不变

#### Scenario: 只用于方案
- **WHEN** 用户不同意把某条红线用在直接改动上
- **THEN** 只写 `target: design` 的那一条

### Requirement: cleanup 参数先诊断、确认后再修

用户要做存量清理时，skill SHALL 仍先运行 `rulemason check --json`。`next.code` 为 `init`、`fix_manifest`、`upgrade_machine` 或 `update` 时 MUST 按识别表停下，不诊断也不改文件。为 `fill_project_info`、`manual_lint`、`fix_gitignore` 或 `none` 时进入清理。不带模块名时 SHALL 只输出诊断、不改任何文件，汇报最后一行给出下一步怎么指定模块。指定范围时 SHALL 先确认对象是仓库内的文件或目录，计划和提交都使用同一仓库相对路径；仅指定范围时，MUST 先列出计划与建议，用户确认后才改文件。

#### Scenario: 副本还没更新
- **WHEN** `next.code` 为 `update`，用户要求做存量清理
- **THEN** 提示先运行 `rulemason update`，不诊断，不改文件

#### Scenario: 只诊断
- **WHEN** 用户要求清理但没有指定模块，且 `next.code` 为 `none`
- **THEN** 输出全仓诊断且不改任何文件，汇报最后一行说明下一步如何指定模块

#### Scenario: 模块名不是同意
- **WHEN** 用户指定了模块，计划尚未确认
- **THEN** 不改任何文件

#### Scenario: 含空格的文件路径

- **WHEN** 用户指定仓库中存在的 `src/api/old client.py`
- **THEN** 计划把整个路径作为一个文件，范围不扩大到 `src/api`；仅给出不能定位到路径的描述时，先核对对象

### Requirement: 诊断分三层且不另存进度

全仓诊断 SHALL 覆盖每个模块，分三层。硬指标读 ruff 与 ESLint 的「接入前遗留」条目和复杂度。机械软指标用临时参数统计 ruff 的 `ARG`、`ERA`、`BLE`、`S110`、`T201`，并查重复块与缺少文件首行注释，MUST NOT 改项目的 lint 配置。按排序只对前 5 个未完成模块各抽 2 到 3 个最大或最复杂的文件，给出高、中、低三档精简潜力，并举 1 到 2 个例子。有 Node 时用 `npx --yes jscpd@5.4.2`（最少 5 行、50 个 token）查重复，否则仅对 Python 用钉死版本的 `uvx pylint`；离线或下载失败时跳过该列并写明原因。MUST NOT 把该工具写入项目依赖，也 MUST NOT 在安装或 init 时安装。诊断与进度 MUST NOT 写入 `.rulemason/` 或仓库里的新文件；进度用遗留条目是否还在，以及 `git log` 里 `refactor(cleanup):` 开头的提交。

#### Scenario: 不改 lint 配置
- **WHEN** 诊断统计 `ARG` 等未写入基础配置的规则
- **THEN** 使用临时参数，项目的 lint 配置文件保持不变

#### Scenario: 离线查不了重复
- **WHEN** 本机没有 Node，且 `uvx` 下载失败
- **THEN** 重复块这一列空着并写明原因，硬指标与抽样照常给出

#### Scenario: 再次诊断看出进度
- **WHEN** 上次诊断之后，用户提交了 `refactor(cleanup):` 开头、点名某模块的提交，且该模块的遗留条目已删除
- **THEN** 进度从这条提交和遗留条目读出，不读取上次诊断留下的文件

### Requirement: 长流程的工作笔记只放仓库外

长流程清理的分步计划、代理汇报与指标 SHALL 放在用户随计划确认的仓库外固定目录，跨会话可读。按基线、各步和收尾区分记录，注明清理范围与对应提交号。接续时 SHALL 用 Git 核对提交和工作区差异，MUST NOT 用笔记判定完成或暂缓。收尾 SHALL 报告证据位置，保留到用户明确同意删除。必须在仓库内运行的临时文件（如对跑测试）仍 SHALL 放在 Git 已忽略且 lint 不扫的目录，MUST NOT 为此修改 `.gitignore`。

#### Scenario: 会话压缩后接着做

- **WHEN** 用户在新会话提供已确认的证据位置，上一步已提交，下一步仍有工作区改动
- **THEN** 代理能找到原始基线、计划与各步记录，先按范围、提交号和实际 diff 核对，再复用仍适用的证据；仓库里没有新增要提交的笔记

#### Scenario: 确认证据位置

- **WHEN** 用户确认多步清理计划，给出的目录在仓库内或会随会话销毁
- **THEN** 代理在写入证据前说明原因，与用户确认一个仓库外、跨会话保留的位置；只做全仓诊断时不创建证据目录

#### Scenario: 接续时记录过期

- **WHEN** 用户提供的旧记录中，相关源文件或测量口径已经变化
- **THEN** 代理指出受影响的记录，保留原始基线，按相应提交补测需要重取的指标；当前范围的完成和暂缓状态仍从 Git 读取

#### Scenario: 收尾后回查

- **WHEN** 用户完成本轮清理并从新会话回查数字
- **THEN** 可按收尾汇报的位置找到基线、分步记录与最终结果；临时 worktree 的正常回收不删除这些证据

### Requirement: 诊断收尾按稳定顺序给出队列

不带模块名的诊断 SHALL 在最后一行之前列出队列，且 MUST NOT 把队列写入文件。SHALL 按「模块完成只认清理提交」和「暂缓项保留路径与理由」确定队列范围；剔除已完成项，单列暂缓项及理由，测试文件默认单列、点名可清理。工作区干净的 MUST 排在有未提交改动的前面；同组按超标函数数降序（Python 超过 10、前端超过 15；已测有超标、未测、确认无超标依次排列，部分覆盖注明下限），再按软指标条数从多到少，相同则按行数从多到少，仍相同则按模块路径字典序。高、中、低 MUST NOT 决定先后，只标在行旁。只有抽样为低且已确认零超标的干净模块才 SHALL 合成一行并写明这次不做。还有工作区干净且未被合并跳过的模块时，最后一行 SHALL 是按上述顺序的第一条的 `/rulemason cleanup <模块>`。没有这种模块时，最后一行 SHALL 列出有未提交文件的模块里、按同一顺序的第一条要先提交的路径，MUST NOT 进入该模块。这种模块也没有时，最后一行 SHALL 写明这次没有要做的模块。

#### Scenario: 干净的模块排在未提交改动之前
- **WHEN** 模块 A 软指标较少但工作区干净，模块 B 软指标更多但有未提交文件，两者都不是低
- **THEN** 队列里 A 在 B 前面，最后一行是 `/rulemason cleanup A`，B 写明要先提交的路径

#### Scenario: 低潜力不进入现在这一步
- **WHEN** 两个模块均干净且无超标，软指标最多的模块抽样为低，另一个工作区干净的模块为中
- **THEN** 低的模块合成一行并写明这次不做，最后一行是那个为中的模块

#### Scenario: 没有干净且非低的模块
- **WHEN** 工作区干净的未完成模块均确认无超标且抽样为低，另有一个含未提交文件的模块
- **THEN** 最后一行列出有未提交文件的模块里排序第一条要先提交的路径，不进入该模块

#### Scenario: 只剩干净的低潜力
- **WHEN** 未完成的模块都是工作区干净、确认无超标且抽样为低
- **THEN** 最后一行写明这次没有要做的模块

#### Scenario: 超标和未测均保留
- **WHEN** 三个干净模块分别有 9 个超标、复杂度未测、确认无超标，抽样都为低
- **THEN** 推荐第一个，第二个标明缺测原因并保留，只有第三个归入这次不做

#### Scenario: 顺序不落文件
- **WHEN** 诊断给出队列
- **THEN** 仓库里不新增队列文件，`.rulemason/` 也不写入这份顺序

### Requirement: 模块完成只认清理提交

当前分支可达历史中，完成提交的标题 SHALL 为 `refactor(cleanup): <仓库相对路径>`，前缀之后的整段是一个路径。文件只覆盖自身；目录覆盖自身及该次提交树中实际存在的后代，暂缓例外另列。计划 SHALL 标明最后一个有实际改动的步骤；用户在这一步提交完成标题，前面仍用 `refactor(cleanup-step): <模块> 第 N 步`。工作区修改和阶段提交 MUST NOT 算完成。skill MUST NOT 自行提交或要求补空提交。尚有计划步骤时，收尾给出继续本范围的命令；全部做完时才提示完成提交。

#### Scenario: 改完但还没提交
- **WHEN** 某模块的清理改动还在工作区，历史里没有指向它的 `refactor(cleanup):` 提交
- **THEN** 下次不带模块名的诊断仍把它排进队列，不把它算完成

#### Scenario: 提交之后跳过
- **WHEN** 用户提交了 `refactor(cleanup): api/app/ai`
- **THEN** 之后的队列跳过 `api/app/ai`

#### Scenario: 分阶段提交
- **WHEN** 一个模块的清理分三步做，前两步各自提交为 `refactor(cleanup-step): web/features/generate 第 1 步`、`第 2 步`，第三步还没做
- **THEN** 不带模块名的诊断仍把 `web/features/generate` 排进队列；第三步做完、用户提交 `refactor(cleanup): web/features/generate` 之后才跳过它

#### Scenario: 计划还有步骤没做完
- **WHEN** 一个模块的计划分三步，这一轮做完了第 1 步
- **THEN** 收尾请用户提交 `refactor(cleanup-step): <该模块> 第 1 步`，不把该模块视为已完成，最后一行是 `/rulemason cleanup <该模块>`，不给出下一个模块

#### Scenario: 最后一步做完
- **WHEN** 同一个模块已有第 1、2 步的阶段提交，这一轮做完了第 3 步，计划的步骤全部完成
- **THEN** 收尾请用户提交 `refactor(cleanup): <该模块>`，把该模块视为已完成，最后一行给出下一个模块

#### Scenario: 完整路径与同名前缀

- **WHEN** 历史里只有目录 `src/api-v2` 的完成提交
- **THEN** `src/api` 及其文件仍可入队；反向也成立。只完成 `src/api/a.py` 时，父目录中的其他文件仍可入队

#### Scenario: 历史记录不能唯一确定范围

- **WHEN** 旧标题在路径后附有说明，整个标题余下部分无法对应到该提交树里的路径
- **THEN** 诊断列出该记录供核对，保留候选项；已有完整路径的旧标题仍生效，提交正文里引用其他完成标题不构成完成记录

#### Scenario: 清理期间发现最后一步没有实际改动

- **WHEN** 最后一个有改动的步骤尚未提交，余下收尾只有复核
- **THEN** 把完成标题用于该实改步骤；如果所有实改已按阶段提交，提示缺少完成记录，保留未完成状态，不建议补空提交

### Requirement: 修完模块后指出下一个且不自动改

修完一个模块的收尾 SHALL 先提示用户将最后一步的实际改动提交为 `refactor(cleanup): <该模块>`，明确列出本轮暂缓项。这一轮 MUST 先排除刚做完的模块，即使该提交还没落地；之后不带模块名的诊断 MUST 仍只认提交。随后 SHALL 将本轮收尾范围排除在推荐之外，按同一顺序从其余未完成且未暂缓的候选项中重算下一个：沿用诊断的测试排除范围、硬指标优先顺序及并列规则，使用当前测量结果。MUST NOT 再抽样，也 MUST NOT 用高、中、低过滤。还有工作区干净的未完成模块时，最后一行 SHALL 是排序后第一条的 `/rulemason cleanup <模块>`，MUST NOT 因此开始修改。没有时，最后一行 SHALL 列出有未提交文件的模块里按该顺序的第一条要先提交的路径，MUST NOT 进入该模块。这种模块也没有时，最后一行 SHALL 写明这次没有要做的模块。用户随后输入清理命令时 MUST 先列计划并等确认。

#### Scenario: 收尾指出下一个
- **WHEN** 一个模块的修改已经做完，历史里还有另一个未完成且工作区干净的模块
- **THEN** 收尾请用户提交 `refactor(cleanup): <该模块>`，最后一行是下一个模块的命令，并且没有改下一个模块的文件

#### Scenario: 下一个有未提交文件
- **WHEN** 重算后没有工作区干净的未完成模块，但有含未提交文件的模块
- **THEN** 最后一行列出有未提交文件的模块里排序第一条要先提交的路径，不进入该模块

#### Scenario: 没有下一个
- **WHEN** 重算后没有未完成的模块
- **THEN** 最后一行写明这次没有要做的模块，不改文件

#### Scenario: 进入下一个仍要确认
- **WHEN** 用户按收尾的最后一行输入了下一个模块
- **THEN** skill 先列出该模块的计划与建议，用户确认前不改文件

### Requirement: 清理命令前写明这次要做的事

诊断的最后一行是 `/rulemason cleanup <模块>` 且已有该模块抽样例子时，该命令之前 SHALL 有一句这次要做的事。这句话只用该模块已经抽到的 1 到 2 个例子，写明要动的位置、要做的事，以及软指标里哪一类不算这次要清的内容。只给这一条命令点名的模块写这句。MUST NOT 把这句写入文件。这句 MUST NOT 代替进入该模块后的计划，也不是用户确认。最后一行是要先提交的路径，或写明这次没有要做的模块时，不写这句。

#### Scenario: 命令前点明要做的事
- **WHEN** 最后一行将是某模块的清理命令，该模块的例子指出两处可以合并的代码，且多数软指标来自项目日常不检查的一类
- **THEN** 命令前一句点明要合并的位置，并写明那一类不算这次要清的内容，最后一行仍是该命令

#### Scenario: 前五个都已跳过
- **WHEN** 推荐第六个尚未抽样的模块
- **THEN** 标明未抽样，说明进入计划后确定具体改动，不编造例子

#### Scenario: 这一句不是同意
- **WHEN** 用户随后输入该清理命令
- **THEN** skill 仍先列出该模块的计划，用户确认前不改文件

#### Scenario: 没有可进入的模块
- **WHEN** 最后一行是要先提交的路径，或写明这次没有要做的模块
- **THEN** 不另写一句要做的事，也不新增文件

### Requirement: 收尾沿用同一次抽样里的下一句

修完一个模块的收尾 SHALL 先按既有规则重算下一个，且 MUST NOT 重新抽样。同一次诊断的抽样里已有下一模块的 1 到 2 个例子时，下一条 `/rulemason cleanup <模块>` 之前 SHALL 用那些例子写成同样的一句。同一次诊断里没有这些例子时，收尾只给命令或要先提交的路径，并写明具体改哪些等进入该模块后的计划。MUST NOT 把这句写入文件，也 MUST NOT 因此修改下一个模块。

#### Scenario: 同一次诊断里已有例子
- **WHEN** 收尾重算出下一个工作区干净的模块，且同一次诊断已经为它举过例子
- **THEN** 命令前用那些例子写明这次要做的事，最后一行是该命令，不改该模块的文件

#### Scenario: 新会话没有那句
- **WHEN** 收尾重算时，同一次诊断里没有下一模块的例子
- **THEN** 只给出命令或要先提交的路径，写明具体改哪些等进入该模块后的计划，不重新读文件来补这句

### Requirement: 清理时只展示巡检变化

存量清理可以继续时，汇报 MUST NOT 包含识别表，MUST NOT 列出各层里写着「齐全」的行，也 MUST NOT 列出巡检里值为「一致」的项。这次对话的第一次清理 SHALL 写一行 `next.code`，并列出巡检里值不是「一致」的项及其子行、各层里不是「齐全」的行；汇报第一行不是「日常巡检：一切一致」时 SHALL 带上该行。同一对话里再次清理时，这些行没变 SHALL 只写「巡检与这次清理开始时相同」；有变 SHALL 只列变了的行。收尾同样遵守，MUST NOT 以报告全文开头。MUST NOT 把上次巡检写入文件。新对话的第一次清理重新列出不是「一致」的项。`next.code` 要停下时 MUST 把 `text` 原样放进汇报，不诊断也不改文件。

#### Scenario: 这次对话第一次进入模块
- **WHEN** 这次对话还没有做过存量清理，`next.code` 为 `none`，巡检里有一项不是「一致」，其余为「一致」，各层都是「齐全」
- **THEN** 汇报有一行 `none` 和那一项及其子行，没有识别表，没有「齐全」和「一致」的行，然后是该模块的计划

#### Scenario: 下一个模块的巡检没变
- **WHEN** 同一对话里进入下一个模块，`next.code` 仍为 `none`，上次列出的那些行都没变
- **THEN** 汇报写「巡检与这次清理开始时相同」，不重复那些行，没有识别表，然后是计划

#### Scenario: 同一对话里巡检变了
- **WHEN** 同一对话里再次清理，有一项从「一致」变成了别的内容，其余没变
- **THEN** 只列出变了的那一项，不贴识别表，也不重复没变的行

#### Scenario: 入口要停下
- **WHEN** 用户要求存量清理，`next.code` 为 `update`
- **THEN** 汇报原样包含 `text`，不诊断，不改文件

#### Scenario: 收尾不把全文放在最前
- **WHEN** 同一对话里一个模块已经做完，收尾重算下一个
- **THEN** 收尾不以报告全文开头；巡检行没变时写「巡检与这次清理开始时相同」

#### Scenario: 不保存上次巡检
- **WHEN** 清理汇报按上面的规则少贴了巡检
- **THEN** 仓库和 `.rulemason/` 都不新增上次巡检的记录

### Requirement: 补项目信息时不抄共享口径

skill 补项目信息时，写进项目指令的命令表与红线 SHALL 只写本项目的命令、路径与事实。共享规则里已有的处理口径（如「只修本次改动引入的问题」）MUST NOT 抄进项目指令，以 `.rulemason/` 副本为准，免得共享口径升级后两处说法不一致。

#### Scenario: 用户想在命令表旁写 ruff 口径
- **WHEN** 补项目信息时，用户提出在命令表的 ruff 一行旁写「改到的文件一并修掉」
- **THEN** skill 说明这类口径以共享规则为准，命令表只写 ruff 命令；用户坚持要与共享口径不同时，写成项目自己的规则并注明与共享口径不同之处

### Requirement: 存量清理正文单独成文件

存量清理的做法（入口闸门之后的诊断、修一个模块的各步、完成标记与收尾）SHALL 写在 skill 目录下的 `cleanup.md`，`SKILL.md` 只保留入口：用户要做存量清理时读 `cleanup.md` 并照做。补项目信息、日常巡检、启用判断等其他用途 MUST NOT 要求读 `cleanup.md`。

#### Scenario: 日常巡检
- **WHEN** 用户在已接入项目运行 `/rulemason` 做日常巡检
- **THEN** 按 `SKILL.md` 做完巡检，不读 `cleanup.md`

#### Scenario: 要做存量清理
- **WHEN** 用户输入 `/rulemason cleanup`
- **THEN** 按 `SKILL.md` 第 1 节过完入口闸门后，读同目录的 `cleanup.md` 并按它诊断

### Requirement: 清理正文开头写明七条原则

`cleanup.md` SHALL 在入口之前用七条一行的原则统领后文：被按名字或原文依赖的东西不动；等价证据独立于测试通过，对跑测试先见过它失败，改前一侧使用改前提交的项目代码（含本轮改过的共用文件），核实每个声称覆盖的场景确实执行目标行为、选用的观测项能捕获相应差异，长任务以实际执行者的最终汇总为准；指标是手段，指标变好而读者没得到好处就放弃这一处；lint 因重构要求改语义时放弃这处重构；代理只改清单内的东西，行为差异逐项披露；状态以 git 为准，笔记带提交号；前后对比用同一条命令和参数。后文没写到的情形 SHALL 按这七条判断；代理指令 SHALL 附上这七条。

#### Scenario: 规则没写到的情形
- **WHEN** 清理中遇到后文没写到的情形，例如收拢重复代码后抛出的异常类型变了
- **THEN** 代理按「行为差异逐项披露」在汇报里写明，由主会话决定，不自行认定等价

#### Scenario: 改前副本加载了当前共用文件
- **WHEN** 两侧入口各自来自对应版本，但实际导入的共用文件都来自改后工作区
- **THEN** 将受影响场景标为待复验，固定改前依赖到基线提交，重新运行后才能报告比较结果

#### Scenario: 用例运行但目标行为未被比较
- **WHEN** 某个声明的场景没有执行目标分支，或预期比较日志却无法捕获人为引入的日志差异
- **THEN** 指明未覆盖的场景或观测项，修正后复跑该范围，不能把原有通过数作为其等价证据

#### Scenario: 后台长任务仍在执行
- **WHEN** 启动器已退出，实际执行者尚未输出本轮的最终汇总
- **THEN** 报告状态为未完成；取得最终结果并核对执行范围之后，才汇报通过、失败及未覆盖项

### Requirement: 清理的等价证据与代理汇报

修一个模块时，代理汇报 SHALL 附等价性自查表，逐项写组件类型或位置、条件位置、求值时机、依赖数组、对象键序、默认值、副作用顺序有无变化，没有变化写「无」；「被测试钉住」的结论 MUST 附测试文件与行号，「没被钉住」的结论 MUST 附检索用的命令。影响重构取舍的「等价、恒真、键集不同、参数必传」等结论 MUST 附源码文件与行号或可复算的比对命令；主会话 SHALL 核对相关调用链或实际数据再采纳，缺证据时保留原行为并说明缺口。代理 MUST NOT 补首行注释或改清单外的文件。主会话复核 SHALL 逐项看依赖数组变化、`eslint-disable` 增减与清单外文件，并确认本轮新增文件里每个 `export` 都有外部引用。

#### Scenario: 代理顺手补注释
- **WHEN** 代理改到一个缺首行注释的文件，打算顺手补上
- **THEN** 不补，诊断里缺首行注释一项单列、不算这次要清的内容

#### Scenario: 新建共用模块多导出一个常量
- **WHEN** 本轮新建的共用模块导出了一个只在文件内用的常量
- **THEN** 主会话复核时去掉这个 `export`

#### Scenario: 主会话核对代理对行为的判断
- **WHEN** 代理以「两个映射的键集不同」为由建议保留一段分支逻辑，但给出的命令算出两组键相同
- **THEN** 主会话按可复算结果纠正汇报，再依据实际调用点决定是否改动；调用方尚未核实时保留原行为

### Requirement: 清理目标按计划选，复杂度与行数分开看

列计划时 SHALL 在「拆到下一档以内」与「当前上限留余量」中选一个复杂度目标，并按这批代码是否常与上游同步说明理由；复杂度与行数 SHALL 分开预估，计划 MUST NOT 承诺减行。只能靠透传大量参数才能拆开的函数 SHALL 放弃拆分并在汇报写明。项目保留全局复杂度上限时，收尾 SHALL 报告该范围内实测的超标个数与最高值。

#### Scenario: 拆分要透传 24 个参数
- **WHEN** 一个组件只有把 24 个 props 逐个传给子组件才能降到目标以下
- **THEN** 放弃这处拆分，汇报写明原因与当前复杂度

#### Scenario: 常同步上游的分支
- **WHEN** 清理所在的分支每周合并上游
- **THEN** 计划选「当前上限留余量」，并写明是为了减少与上游的冲突

### Requirement: 读源码断言原文的测试在诊断与计划里列出

诊断 SHALL 为每个模块列出被读源码断言钉住的文件、读它的测试与钉住的片段。进入模块列计划时 SHALL 逐个核对这些测试截取用的锚点是否还在源码里，找不到的报为「过期锚点」。把这类断言改写成渲染断言 SHALL 只作为可选前置步骤，须用户同意，并按检查点「改既有测试时」逐条汇报改前改后。

#### Scenario: 锚点已经不存在
- **WHEN** 一个测试用 `indexOf` 找一个早已删掉的函数名当切片终点
- **THEN** 计划里把它报为过期锚点，说明这个测试目前没有钉住任何东西

#### Scenario: 用户不同意改写测试
- **WHEN** 计划提出把 5 处读源码的断言改成渲染断言，用户没有同意
- **THEN** 不改这些测试，被钉住的片段在拆分时保持原样

### Requirement: 前端复杂度用随 skill 分发的探针统计

存量清理在诊断、改前、改后统计前端函数复杂度时，SHALL 用 skill 目录下的 `complexity-probe.mjs`：以项目自己的 ESLint 运行，阈值与解析插件的来源目录由环境变量给出，只开 `complexity`、不做类型检查。被测文件 SHALL 取自项目 lint 实际检查过的清单；结果的文件数 MUST 与清单一致且没有解析失败或被忽略的条目，否则这次数字不计。在临时 worktree 里取改前数字时，ESLint 与插件 SHALL 借用主工作区，MUST NOT 在 worktree 里装依赖。项目 ESLint 低于 9 时 SHALL 空出这一列并写明原因。

#### Scenario: 全局上限掩盖了超过 15 的函数
- **WHEN** 项目前端的全局复杂度上限是 30，`lint` 不报任何复杂度问题
- **THEN** 诊断用探针以 15 为阈值统计，报出超过 15 的函数个数与最大值，项目的 lint 配置不变

#### Scenario: 项目忽略的文件
- **WHEN** 项目 lint 忽略了一批不是 ES 模块的插件脚本
- **THEN** 探针只测项目 lint 实际检查过的文件，不去解析这些脚本

#### Scenario: worktree 里没有依赖
- **WHEN** 动手之后要在改前提交的临时 worktree 里补取复杂度
- **THEN** 在 worktree 里与主工作区 lint 目录同一层的目录下，用主工作区的 ESLint 运行探针，文件清单用相对路径，`PROBE_ROOT` 指向主工作区，worktree 里不装依赖

#### Scenario: 改前那棵树里没有新建的文件
- **WHEN** 清单里有这次新建的共用模块，要在改前提交的 worktree 里取改前数字
- **THEN** 先去掉清单里在 worktree 中不存在的文件再运行，结果的文件数按去掉后的清单核对

#### Scenario: 项目没装 TypeScript 解析器
- **WHEN** 项目只有 HTML 内联脚本与普通 JS，没有装 `typescript-eslint`
- **THEN** 探针照常统计 JS 与 HTML，输出里写明 TS 文件未测

### Requirement: 清理报告按文件和函数复算复杂度

存量清理汇报 Python 或前端的逐函数复杂度时，skill SHALL 从两侧的完整测量结果生成明细。每条带相对路径、该侧的行号和实测值。只有同一路径内两侧各唯一出现的具名函数 SHALL 配对；单侧唯一的名称标为新增或消失。匿名函数及任一侧有重名的函数 MUST 按侧分列并标明无法配对。汇报引用的逐函数数字 MUST 取自生成的表。

#### Scenario: 原函数拆出一个新函数

- **WHEN** 同一文件内，改前 `parse` 为 19，改后 `parse` 为 1，新函数 `readPart` 为 7
- **THEN** 表中 `parse` 为 19 → 1，`readPart` 单列新增 7；复算同一输入得到相同的表

#### Scenario: 重名、匿名及移动文件

- **WHEN** 同一文件改前有两个同名方法、改后剩一个，另有匿名回调和从另一文件移入的具名函数
- **THEN** 三条同名记录与匿名记录各自按侧、路径及行号列出；跨文件移动记为原路径消失和新路径新增

### Requirement: 清理报告区分超标、等于阈值与未测

每种语言 SHALL 分别使用同版本工具、同一取数口径，逐侧列出最高值、超过报告阈值的数量、等于阈值的数量和分支合计（各函数复杂度减 1 后相加）。分支合计只用来观察拆分是否消掉了分支，计划与汇报 MUST NOT 把它当作要达到的目标。汇报 SHALL 记录每侧版本依据、文件范围、工具版本、报告阈值、原始输出位置与复算命令。临时豁免不得遮住范围内的函数。数据不完整或工具不可用时 MUST 说明缺失范围及原因，不能将未测写为零。

#### Scenario: 恰好等于阈值

- **WHEN** 报告阈值为 15，一侧三个函数分别为 14、15、16
- **THEN** 该侧最高值为 16，超过阈值和等于阈值各 1 个；阈值为 15 的函数可在表里定位

#### Scenario: 原项目抑制了复杂度告警

- **WHEN** Python 文件有按文件豁免或行内 C901 豁免，或 ESLint 将某条复杂度告警放在抑制列表
- **THEN** 范围内的该函数计入对应语言的明细与汇总，项目原有 lint 配置保持原样

#### Scenario: 输入不可用与有效空范围

- **WHEN** 一侧 lint 解析失败、缺少应测文件或缺少报告工具
- **THEN** 汇报说明哪一侧无法复算及原因，不给出该次前后对比；经文件清单确认该侧确实没有可测函数时，数量为 0，最高值标为无

#### Scenario: 拆函数不改变分支合计

- **WHEN** 一个复杂度 21 的函数改成复杂度 3 的主函数加复杂度 8、7、6 的三个函数，分支一个没少
- **THEN** 报告的分支合计改前 20、改后也是 20，不因多出三个函数而变大；汇报照实写，不把合计下降当作目标

### Requirement: 暂缓项保留路径与理由

用户确认在已清理目录内暂缓某个文件或子目录时，skill SHALL 给出完成提交正文，每条暂缓记录含仓库相对路径与非空理由。下次诊断 SHALL 单列暂缓路径与理由，并从自动推荐中排除；其余已处理项按完成范围判定。较新的有效完成提交覆盖同一路径时 SHALL 更新该路径的状态。遇到无法解析或越出本次范围的暂缓记录，MUST 提示核对，该次目录完成记录不能用于跳过未经确认的候选项。

#### Scenario: 目录已经收尾，下面有一个暂缓文件

- **WHEN** 用户完成 `src/api`，并在该次提交中暂缓 `src/api/old client.py`，理由为「等待上游稳定」
- **THEN** 下次诊断显示该目录已收尾且有暂缓，列出文件及理由；其余已处理文件不再推荐，新加入且在原提交树中不存在的文件仍可推荐

#### Scenario: 单独完成暂缓项

- **WHEN** 随后用户明确清理上述文件，完成并提交了该文件的完整路径
- **THEN** 新诊断将文件列为已完成，其他仍有效的暂缓项及理由保持可见

### Requirement: 拆函数前先给分支归类

修一个模块时，代理指令 SHALL 要求代理在拆函数之前先给分支归类：用来挡掉非法输入的分支改成提前返回；各分支只是数据不同的改成映射表或派生表，React 代码照 react.md「重构等价性」对映射表键的限制；同一判断出现在多处的合并。三类都不是的分支 SHALL 按计划的复杂度目标拆成有名字的小函数，只能靠透传大量参数才能拆开的仍放弃拆分；保留 `if` 是正常结果，MUST NOT 为减少分支引入只有一个实现的策略或多态。要改数据形状才能消掉的分支（如几个布尔字段其实是一个状态）超出等价重构，代理 MUST NOT 改，SHALL 写进汇报的「建议另起 change」，附文件、行号与建议的改法。

#### Scenario: 分支只是数据不同
- **WHEN** 一个函数按封闭的状态联合类型分出 5 个分支，每个分支只返回不同的文案与颜色
- **THEN** 代理改成以该联合类型为键的映射表，不把 5 个分支各拆成一个函数

#### Scenario: 分支是业务逻辑本身
- **WHEN** 一个函数的分支各自调用不同的接口、写不同的字段，不属于前三类
- **THEN** 代理把它们拆成有名字的小函数并保留 `if`，汇报不把保留 `if` 记为未完成

#### Scenario: 要改数据形状才能消掉
- **WHEN** 代理发现 `is_draft`、`is_pending`、`is_published` 三个布尔字段的组合分支其实是一个状态
- **THEN** 代理不改数据形状，在汇报「建议另起 change」里写明文件、行号与建议的改法（合成哪一个状态、怎么划分）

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

### Requirement: 存量清理补齐抽样上限、放行、红线与重测口径
`skills/rulemason/cleanup.md` SHALL 写明：诊断抽样只抽队列前 5 个未完成模块（其余标「未抽样」，按不是低处理且不并入「潜力为低」汇总）；查重复被权限拒绝时先请用户放行这一条；计划阶段写明 Python 新函数复杂度目标、状态载体不算多余抽象、碰到哪些红线，并在判断已启用时于计划确认后跑一次 `rulemason judge --direct <文件>`（分步不重跑）；碰到红线的在复核后收尾前做一次只读审查；当前提交已变时重测基线并另存；收尾量取整个 lint 范围仍超标的文件并写明改前数字出处。

#### Scenario: 诊断抽样与查重复放行
- **WHEN** 检查 `skills/rulemason/cleanup.md` 的诊断说明
- **THEN** 写明只抽队列前 5 个未完成模块、其余标「未抽样」，以及查重复被权限拒绝时先请用户放行这一条

#### Scenario: 计划红线、判断、状态载体、重测与全局复量
- **WHEN** 检查 `skills/rulemason/cleanup.md` 的修一个模块、恢复、复核与收尾说明
- **THEN** 包含 Python 复杂度目标、状态载体例外、红线对照与只读审查、`rulemason judge --direct` 时机、提交变化后重测基线及收尾量取整个 lint 范围

### Requirement: 诊断披露阶段记录与测量范围

诊断 SHALL 列出只有阶段提交且尚无有效完成记录的路径和阶段提交号供核对，不推断完成。诊断和收尾 MUST 统一测试排除范围，按相同工具、参数和文件范围查重。注明检测下限，人工发现的相似逻辑另列，缺测写原因，MUST NOT 填零或比较不同工具的结果。

#### Scenario: 同名阶段与已完成项
- **WHEN** 两个路径都有阶段提交，只有其中一个后来完成
- **THEN** 只对未完成的路径提示可能漏了完成标记，保留候选

#### Scenario: 测试目录有大量重复
- **WHEN** 测试目录有重复且生产代码查重无命中
- **THEN** 测试单列，诊断和收尾均不自动推荐测试，报告说明检测范围及局限

### Requirement: 清理计划先核实删除依据及影响范围

清理计划 SHALL 先列删除候选和保留项，再安排重构。按文件内生产引用、文件外生产调用、仅测试引用、无调用、动态或证据不足分类，附检索命令与范围。接口实现或同名声明不能单独证明有调用。用户确认前 MUST NOT 删除候选。参数变动须列调用点，保留原求值顺序、副作用和异常。模块外路径与所属模块须单列，未授权或新发现的越界改动 MUST 暂停该项，收尾核对实际差异与清单。

#### Scenario: 只有测试导入的函数
- **WHEN** 导出函数仅由测试导入，但文件内生产逻辑也调用它
- **THEN** 保留实现，标明内部调用，不列为死代码

#### Scenario: 动态分派与刻意保留
- **WHEN** 接口方法有多份实现，注册表动态分派或注释指明刻意保留
- **THEN** 记录声明和调用的区别，保留待核对并列出理由

#### Scenario: 跨模块调用仍会抛错
- **WHEN** 未使用参数的实参会访问数据库，调用方在指定模块之外
- **THEN** 列出路径、所属模块、求值行为及异常，未经确认不改调用方，无法保持行为时放弃此项

### Requirement: 删除界面文件后复核关联文案键

清理删除界面文件时 SHALL 以删除前使用的键为限核对全仓剩余使用点。按键汇总疑似遗留及涉及语言，动态引用或范围不完整的列为待核实。MUST NOT 自动删除资源。

#### Scenario: 多语言资源和动态引用
- **WHEN** 删除页面使用了独占键、其他页面仍在用的共享键及可能由动态前缀拼出的键
- **THEN** 独占键按键列一次并附各语言，排除共享键，动态键单列待核实，保留资源文件

### Requirement: 汇报和拟提交正文的数字可以复算

存量清理 SHALL 以原始基线覆盖所有步骤，用实际命令、范围、提交和原始输出支持统计。区分已提交、暂存、未暂存及未跟踪内容，按路径、场景或观测项去重。测试先行时记录改前失败数、首条原因与复跑结果；行为保持型对跑记录两侧比较和植入差异的失败证据。缺记录 MUST 明示未存档，不臆测结果。

#### Scenario: 跨步新增及重跑
- **WHEN** 首步已提交一个文件，末步另有一个未跟踪文件，同一观测项重跑两次
- **THEN** 显示两个不同的新增路径及各自来源，观测项只计一次，缺失的失败记录标为未存档

### Requirement: 对跑临时文件与证据分开

临时对跑文件 SHALL 优先放仓库外。确需在仓库内时 MUST 分别证实 Git 忽略及项目 lint 实际排除。收尾移走本轮临时文件并重跑完整适用的 lint，证据保留到用户同意删除。

#### Scenario: 只有 Git 忽略
- **WHEN** 忽略目录仍被项目 lint 扫描
- **THEN** 换到仓库外运行或说明阻塞，不修改项目忽略配置

### Requirement: 暂缓记录续行与交付预检

完成提交正文 SHALL 兼容历史单行 JSON 数组；长记录在左方括号后及元素间各换一次行，续行各缩进两格，限于当前记录。MUST 保持两个字符串、非空理由、路径边界及坏记录保留候选的约束。存在项目提交校验时交付前用其校验完整拟稿，失败或无法运行时说明阻塞，不截断、不自行提交。

#### Scenario: 长路径和相邻记录
- **WHEN** 第一条暂缓记录的理由另起缩进行，第二条为单行数组
- **THEN** 分别恢复两个路径和完整理由，检查完整提交的限长

#### Scenario: 续行损坏
- **WHEN** 首条记录未闭合而下一行已是另一条记录
- **THEN** 提示错误及提交号，不吞下下一条，保留未经确认的候选

### Requirement: 补项目信息时确认测试前提

技能 SHALL 请用户确认依赖服务、工具版本、非敏感开关、本机与 CI 差异及可选检查补跑方法，只在项目命令表旁补充已确认的事实。MUST NOT 抄入凭据、自动换环境重试或覆盖已有定制命令。

#### Scenario: 有可选前提
- **WHEN** 本机需要额外工具运行可选检查
- **THEN** 经确认在命令表旁写明工具版本和脱敏补跑方法

#### Scenario: 保留旧命令
- **WHEN** 项目已有自定义命令且无额外前提
- **THEN** 不添加占位，不更改原命令

### Requirement: 按需审查本次改动的质量

用户要求增量审查时，skill SHALL 使用明确基线与工作区的同口径测量，列出新增超标、变差、改善、无法确认和未测原因。提醒 MUST NOT 修改工作区、影响常规巡检或成为 lint 门禁。

#### Scenario: 豁免文件同时改善与恶化
- **WHEN** 已注明豁免的文件中最高值下降，另一个函数越界或继续恶化
- **THEN** 分别列位置与前后值，标出豁免文件，保留改善，不重复提醒未变旧问题

#### Scenario: 身份不确定
- **WHEN** 遇到重名、匿名、消失和疑似移动或改名
- **THEN** 写明无法确认原因并提示人工复核，不强配对或断言新增

#### Scenario: 软提醒
- **WHEN** 出现新增未用参数或同一块内同行连续调用
- **THEN** 提示核对接口，同行检查标为试验，不把单条返回当作连续调用

#### Scenario: 缺失与空集
- **WHEN** 找不到基线、工具不可用、解析失败或本次无相关改动
- **THEN** 区分未测及其原因与无检查对象，不以零代替缺测

### Requirement: 增量提醒按证据确定范围和优先级

按需审查 SHALL 将缺测限制在受影响范围。新增超标、新超标和继续恶化 MUST 优先于改善。无法稳定配对时不得推断改善。未用参数按可见线索区分用途，仍仅为候选。

#### Scenario: 不相关文件未测
- **WHEN** 基线为空函数集，某文件语法错误，另一个新文件有超标函数
- **THEN** 前者列未测，后者列新增超标，不能全局降级

#### Scenario: 迁移与重复告警
- **WHEN** 存在疑似移动或改名及未变的匿名超标
- **THEN** 待核对的迁移单列，不重复提醒位置和值均未变的旧项

#### Scenario: 参数和调用
- **WHEN** 普通函数、回调、方法或特殊形式参数未用
- **THEN** 给出相应核对建议，同行调用继续按行去重且不阻断

### Requirement: 只读核对清理历史与统计

清理技能 SHALL 提供随附的只读工具，按提交树、路径分量和祖先关系列出完成、暂缓、阶段与待确认记录。统计 SHALL 从原始基线核对最终变化与来源，按需复用已有复杂度报告。工具 MUST NOT 自动提交、修改用户文件或持久化清理进度。

#### Scenario: 历史证据有歧义
- **WHEN** 仅有阶段、错误暂缓、并行冲突或完成后新增路径
- **THEN** 不把候选标为已完成，列明可追溯证据或缺口

#### Scenario: 多阶段计数
- **WHEN** 同一个文件已提交后再暂存和编辑，同时还有改名与未跟踪文件
- **THEN** 按最终路径去重分别列出新增、修改、删除与改名，未跟踪来源可查，复杂度证据不足不报零

### Requirement: 清理报告复算验证证据

清理技能的 evidence 模式 SHALL 按仓库外清单核对原始起点和范围，按唯一标识分别复算场景、观测项、植入及捕获结果，保留来源命令、相对文件、复跑与冲突。缺失数据 MUST NOT 当成零或通过，不执行记录中的指令。

#### Scenario: 两次运行同一项
- **WHEN** 两步运行同一项且结果不同
- **THEN** 覆盖只计一次，保留两处依据和冲突，报告未通过

#### Scenario: 缺证与越界
- **WHEN** 缺少报告、计划项未执行或引用越界
- **THEN** 标明缺证或拒绝输入，不采信不完整的数字

#### Scenario: 原始差异
- **WHEN** 计划起点后已有多次提交
- **THEN** 文件差异沿用原始提交与同一范围，复杂度未提供时独立标明

### Requirement: 清理提交说明拟稿预检

清理技能的 draft 模式 SHALL 使用清单、Git 历史及复算结果生成提交说明，核对原始范围、范围外路径和阶段。不得写入仓库或提交。缺证、状态矛盾和配置检查未完成时 MUST NOT 标为可交付。

#### Scenario: 实改未完成
- **WHEN** 计划还有后续步骤
- **THEN** 只给出阶段标题，不计为完成。没有待提交差异时不建议空提交

#### Scenario: 完成与暂缓
- **WHEN** 最后一步生成目录完成标题
- **THEN** 保留仍有效的历史暂缓路径和理由，支持原来的一行和三行格式，未授权的范围外文件阻止交付

#### Scenario: 本地检查
- **WHEN** 项目配有 commitlint
- **THEN** 仅显式请求时向本地工具传完整拟稿。缺工具、未运行、失败或字段超限时保留原文，阻止交付，不下载工具

### Requirement: 最终验证与阶段证据分开

清理报告 SHALL 按计划区分实际覆盖、执行次数、最终通过和历史失败。未明确缩小最终清单时默认全部必需。不得自动执行记录命令。

#### Scenario: 早期成功但最终未执行
- **WHEN** 早期通过，按清单顺序最后一条最终记录缺证、未执行、失败或根本没有最终记录
- **THEN** 显示缺口并禁止完成拟稿，保留早期记录和其他可确认数据

#### Scenario: 分步或无须复跑
- **WHEN** 尚处阶段交付，或计划明确某项无须最终复跑
- **THEN** 允许使用有效阶段证据，历史失败或冲突仍阻止交付

### Requirement: 清理验证绑定文件内容

清理工具 SHALL 只读输出验证范围的文件摘要并对照被采用的运行记录，覆盖已跟踪、未跟踪且未忽略的文件及声明的范围外路径。不保存源码，不自动执行验证。旧证据可读，缺绑定不得将拟稿标为可交付。

#### Scenario: 内容与路径变化
- **WHEN** 验证后修改、增删、改名或已计划的范围外文件发生变动
- **THEN** 列出失效依据，文件集合变化或无法界定影响时要求完整补验，已确认独立的检查可按依赖复用

#### Scenario: 比较提交目标
- **WHEN** 工作区与暂存区的目标内容不一致
- **THEN** 分开报告两个目标，显式暂存区拟稿保守拦截，绝不改变索引

#### Scenario: 缺证和读取边界
- **WHEN** 证据没有验证时的摘要、指向其他范围或含有不支持的链接
- **THEN** 拒绝交付，不跟随链接读取外部源码
