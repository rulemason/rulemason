# rulekit-cli Specification

## Purpose

规定 `rulemason` 命令行如何一次安装、在任一项目目录用 `init` 接入共享规则、用 `update` 升级、用 `check` 只读检查，使新项目像使用 OpenSpec 一样一条命令完成接入，接入结果可在任何机器、云端 agent 与 CI 中复现。

## Requirements

### Requirement: 一条命令安装

`rulemason` 命令 SHALL 由 PyPI 上名为 `rulemason` 的包提供，判断引擎作为它的子命令 `rulemason judge` 随包安装，不再提供单独的 `jev-judge` 命令。用户 SHALL 能用一条 `uv tool install rulemason` 装好，不需要克隆 rulemason 仓库，也不需要建任何符号链接。包的版本号 MUST 与发布 tag 一致。Jev 的 key MUST NOT 由安装或任何子命令代填。

#### Scenario: 新机器安装
- **WHEN** 用户在一台从未用过 rulemason 的机器上执行 `uv tool install rulemason`
- **THEN** `rulemason --version` 与 `rulemason judge --help` 都可运行，版本号等于 PyPI 上的最新版本

#### Scenario: 没有 key
- **WHEN** 安装完成但 `~/.config/rulemason/env` 与 `~/.config/jev-judge/env` 都不存在
- **THEN** 不创建任何 key 文件；`rulemason judge` 按现有规则走人工模式

#### Scenario: 旧命令不再提供
- **WHEN** 安装 rulemason 后在新环境运行 `jev-judge`
- **THEN** 命令不存在；判断引擎只通过 `rulemason judge` 使用

### Requirement: init 预检

`rulemason init [path]` SHALL 按「项目根按最近的 .rulemason.yaml 确定」找项目根；给出 `path` 时以该路径为项目根。不要求 git。没有 git 时 MUST 提示「无法用 diff 查看改动、副本无法通过仓库共享」后继续。没有 `openspec/` 时：交互运行 SHALL 先问是否以同一份工具选择代跑 `openspec init --tools <所选> --language zh-CN`；`--yes`、用户拒绝或本机没有 `openspec` 命令时 SHALL 只接入「读」层（规则副本、入口块、lint 继承），不写方案写法规则、检查点提示与项目检查点规格，结尾写明「检查点与方案写法需要 OpenSpec，装好后运行 rulemason update 补齐」。`init` MUST NOT 识别 rulekit 0.5 的 `.rulekit.yaml`、`.rulekit/` 或 `../rulekit/` 引用。

#### Scenario: 空目录新项目
- **WHEN** 在一个既没有 git 也没有 `openspec/` 的目录运行 `rulemason init`，用户同意运行 openspec init
- **THEN** 先提示没有 git，再运行 `openspec init --tools <所选> --language zh-CN`，之后继续完成 rulemason 接入；`openspec/config.yaml` 的 `context` 含 zh-CN 语言声明

#### Scenario: 本机没有 openspec
- **WHEN** 项目没有 `openspec/`，且 `openspec` 命令不存在
- **THEN** 输出 openspec 的安装方法，只接入「读」层，结尾写明检查点需要 OpenSpec；项目里没有 `openspec/`

#### Scenario: --yes 且没有 openspec
- **WHEN** 在没有 `openspec/` 的项目运行 `rulemason init --tools claude --yes`
- **THEN** 不运行 `openspec init`，只接入「读」层；`.claude/` 下只有 rulemason 的 skill 副本

#### Scenario: 旧接入方式的项目
- **WHEN** 在 `AGENTS.md` 引用 `../rulekit/rules/` 的项目运行 `rulemason init`
- **THEN** 照常接入，不因该引用停止；旧引用留在原处，由用户自行清理

#### Scenario: rulekit 0.5 格式的项目
- **WHEN** 在有 `.rulekit.yaml`、没有 `.rulemason.yaml` 的项目运行 `rulemason init`
- **THEN** 当作尚未接入的项目接入：新生成 `.rulemason/` 与 `.rulemason.yaml`，`.rulekit.yaml` 与 `.rulekit/` 原样保留，计划里不出现它们

### Requirement: init 选择工具并记录版本

`init` SHALL 提供 OpenCode、Claude Code、Cursor、Codex、Antigravity 的多选：终端里用上下键（或 j / k）移动、空格勾选、回车确认、`a` 全选，一个都没选时回车 MUST 提示「至少选一个」；第一次接入默认全不勾，项目里已有某个工具的目录时只在该项旁标注「检测到」；已有 `.agents/` 时 MUST NOT 给 Antigravity 标注「检测到」。清单已记录工具时预勾记录的工具。标准输入不是终端或平台不支持读单键时 SHALL 退回输入编号的方式。传 `--tools` 时 MUST NOT 提问。选择与 rulemason 版本 SHALL 写入 `.rulemason.yaml`。只为已选工具生成入口；取消某个工具时 SHALL 删除它的入口：skill 副本、`CLAUDE.md` 的 `rulemason:claude` 块（删后文件为空则删除文件）、内容与生成时相同的 `opencode.jsonc`；无法安全删除的 MUST 只报告。

#### Scenario: 非交互选择

- **WHEN** 运行 `rulemason init --tools claude,codex --yes`
- **THEN** 不出现任何提问，`.rulemason.yaml` 记录 `claude`、`codex` 与当前 rulemason 版本

#### Scenario: 第一次用空格勾选

- **WHEN** 项目有 `.claude/` 目录、尚未接入，用户在终端运行 `rulemason init`，按下移、空格、回车
- **THEN** 列表初始一个都没勾，Claude Code 一项旁标注「检测到」；最终只选中用户勾的那一项

#### Scenario: 重跑时预勾已记录的工具

- **WHEN** 清单记录了 `claude`、`codex`，用户在终端运行 `rulemason init` 直接回车
- **THEN** 两项预先勾选，回车后工具选择不变

#### Scenario: 追加工具

- **WHEN** 已接入 Claude Code 的项目再运行 `rulemason init --tools claude,cursor`
- **THEN** 只新增 Cursor 需要的入口，Claude Code 的入口保持不变

#### Scenario: 取消 Claude Code

- **WHEN** 已接入 Claude Code 与 Codex 的项目运行 `rulemason init --tools codex --yes`，`CLAUDE.md` 在 `rulemason:claude` 块外还有项目自己的一段说明
- **THEN** `.claude/skills/rulemason/` 被删除，`CLAUDE.md` 只删去 `rulemason:claude` 块，项目自己的那段说明逐字保留

#### Scenario: 只选 Antigravity

- **WHEN** 尚未接入的项目运行 `rulemason init --tools antigravity --yes`
- **THEN** `.rulemason.yaml` 记录 `antigravity`，生成 `.agents/skills/rulemason/`，不生成 `CLAUDE.md` 与 `opencode.jsonc`

#### Scenario: 取消 Antigravity 且 Cursor 仍在

- **WHEN** 已选 Cursor 与 Antigravity 的项目运行 `rulemason init --tools cursor --yes`
- **THEN** `.agents/skills/rulemason/` 仍在

#### Scenario: 已有 .agents 目录

- **WHEN** 尚未接入、已有 `.agents/` 的项目在终端运行 `rulemason init`
- **THEN** Codex 一项旁标注「检测到」，Antigravity 一项旁没有这个标注

### Requirement: init 生成项目内只读副本

`init` SHALL 把项目用得上的共享规则正文与 lint 基础配置复制到 `.rulemason/`：`code-style.md`、`workflow-gates.md`、`cjk-typography.md` 与 `result-check-contracts.md` 必复制；`python.md` 与 `ruff-base.toml` 只在识别到 Python 时；`react.md` 只在识别到 React 目录时；`eslint-base.mjs` 在有 React 目录或已有 ESLint 配置时；`copy-voice.md` 只在有前端目录或判断已启用时。`rulemason` skill 的正文与附带文件 SHALL 复制到每个已选工具的 skill 发现路径，`.rulemason.yaml` 记录每个生成文件的校验值，副本的有无以清单为准；项目后来出现新语言时由 `update` 补齐。判断层模板 MUST NOT 复制进项目。副本 SHALL 作为项目文件提交，MUST NOT 被手工修改。

#### Scenario: 同事克隆项目
- **WHEN** 同事克隆一个已接入并提交的项目，本机没有装 rulemason
- **THEN** 所选工具能读取 `.rulemason/` 中的规则正文并发现 `/rulemason` skill

#### Scenario: 项目不在 rulekit 的同级目录
- **WHEN** 项目位于任意目录，附近没有 rulemason 仓库
- **THEN** 接入与 ruff 继承照常生效，不出现读取项目外文件的确认

#### Scenario: skill 副本只有一个文件
- **WHEN** 选了 Claude Code 的项目运行 `rulemason init`
- **THEN** `.claude/skills/rulemason/` 下只有 `SKILL.md`、`cleanup.md`、`cleanup-report.mjs`、`complexity-probe.mjs` 与 `complexity-report.mjs`，没有 `templates/`

#### Scenario: 旧项目升级后补上清理正文
- **WHEN** 接入时 skill 副本只有 `SKILL.md` 的项目，升级本机 rulemason 后运行 `rulemason check`
- **THEN** 「接入 生成副本」报出副本与本机版本应生成的不一致并提示运行 `rulemason update`；运行后 skill 的文件都在，清单记录各自的校验值

#### Scenario: Go 项目只拿到通用规则
- **WHEN** 只有 `go.mod` 与 `.go` 文件的项目运行 `rulemason init --tools claude --yes`
- **THEN** `.rulemason/` 下含 `rules/code-style.md`、`rules/workflow-gates.md`、`rules/cjk-typography.md`、`rules/result-check-contracts.md`、`rules/prose-hygiene.md`、`rules/agent-coding-caution.md`、`rules/product-artifact-caution.md`、`README.md`，以及首次种入的 `result-check/prose-hygiene.*.json` 与 `product-artifact.*.json`；没有 `python.md`、`react.md`、`copy-voice.md` 与 `lint/`；`check` 不报缺少副本

#### Scenario: 后来加了 Python
- **WHEN** 上述项目新增 `pyproject.toml` 后运行 `rulemason update`
- **THEN** 补上 `rules/python.md` 与 `lint/ruff-base.toml`，清单记录它们，入口块加上 python.md 的引用

#### Scenario: 从只有探针的版本升级

- **WHEN** 已接入的项目具有上一版的清理正文与探针，更新本机 rulemason 后执行巡检和更新
- **THEN** 巡检提示更新；更新后所选工具的 skill 目录各有一份报告脚本，清单记录其校验值，再次巡检时该副本一致

#### Scenario: 从四份技能文件升级
- **WHEN** 原项目尚无清理核验脚本
- **THEN** 更新补齐所选工具的报告脚本并记录校验值，重复更新保持一致

### Requirement: 中文排版与 result-check 契约规则必复制并被入口引用
`init` 与 `update` SHALL 把 `rules/cjk-typography.md` 与 `rules/result-check-contracts.md` 复制进项目 `.rulemason/rules/`（所有接入项目，与 code-style 同级必复制），清单记录校验值。`AGENTS.md` 的 Code style 标记块 SHALL 列出这两份副本并写明阅读场合；Claude 入口块与新生成的 OpenCode 配置 MUST NOT 导入它们。`check` MUST 在副本缺失或被手改时非 0 退出。既有检查项与无新规则时的项目行为 MUST 在 `update` 补齐后恢复一致。

#### Scenario: 无前端项目也拿到两份规则
- **WHEN** 仅有 Python、无前端的项目运行 `rulemason update`
- **THEN** `.rulemason/rules/` 含 `cjk-typography.md` 与 `result-check-contracts.md`，`AGENTS.md` 的 Code style 块出现对二者的引用

#### Scenario: 手改排版规则副本被查出
- **WHEN** 项目手改 `.rulemason/rules/cjk-typography.md` 后运行 `rulemason check`
- **THEN** 以非 0 退出并报告该副本不一致

#### Scenario: 升级补齐不破坏旧命令表
- **WHEN** 已接入项目从无这两份规则的版本升级并 `rulemason update --yes`
- **THEN** 补上两份副本与 `AGENTS.md` Code style 块里的引用，项目命令表与红线正文不被改写

### Requirement: init 只写 rulekit 标记块

`init` 与 `update` 在 `AGENTS.md`、`CLAUDE.md` 等用户也会编辑的文件中，SHALL 只写 rulemason 标记块（`<!-- rulemason:NAME -->` 与 `<!-- /rulemason:NAME -->` 之间）内的内容；标记块以外的内容 MUST NOT 被修改。`AGENTS.md` SHALL 保留 `## Code style` 与 `## Workflow gates` 标题，并在标记块内引用 `.rulemason/rules/` 下的副本。选了 Claude Code 时，`CLAUDE.md` 的标记块 SHALL 导入 `AGENTS.md` 与适用的共享正文副本，使会话开始即加载九条。该标记块还 SHALL 写明 Claude Code 下自动精简一步使用 `/simplify` 的映射（调用条件、只采纳行为保持的修改、不可用时退回手工精简）；其他工具的入口不写这条映射。

#### Scenario: 已有 AGENTS.md
- **WHEN** 项目已有自写的 `AGENTS.md`，没有 rulemason 标记块
- **THEN** init 只插入标记块，原有各段文字逐字不变

#### Scenario: Claude Code 会话
- **WHEN** 在已接入且选了 Claude Code 的项目开始 Claude Code 会话
- **THEN** 会话上下文包含九条与 workflow-gates 正文，不需要 AI 再去读取文件

#### Scenario: Claude Code 入口带精简映射
- **WHEN** 选了 Claude Code 的项目运行 `rulemason init` 或 `rulemason update`
- **THEN** `CLAUDE.md` 的 `rulemason:claude` 块包含导入与 `/simplify` 映射说明，`AGENTS.md` 与 OpenCode instructions 中不出现 `/simplify`

### Requirement: init 补齐配置并识别命令

`init` SHALL 把共享产物写法基础版中缺少的条目补进 `openspec/config.yaml` 的 `rules`，保留 `context` 与项目追加的条目；为项目实际有的语言写 ruff 或 ESLint 继承，指向 `.rulemason/lint/`（ESLint 认 `export default [`、`export default defineConfig([`、`export default tseslint.config(` 三种写法；已有引用指向不存在或项目外的同名基础配置时改正该路径，不另加引入；新建的 ruff 配置在只有一个 Python 目录且 Python 文件都在其中时放进该目录）；项目没有 `openspec/specs/workflow-gates/spec.md` 时按模板创建。命令表只在 `AGENTS.md` 缺少命令表（表头为「名称 / 命令」或英文「Name / Command」）时，按识别到的包管理与测试目录填入，并标注「自动识别，请确认」；判断与文案检查写「可选，未启用」。

#### Scenario: uv 管理的 Python 项目
- **WHEN** 项目有 `pyproject.toml`、`uv.lock` 与 `tests/`，没有 ruff 配置
- **THEN** 新建继承 `.rulemason/lint/ruff-base.toml` 的 ruff 配置，命令表填入 ruff 与 pytest 命令并标注待确认

#### Scenario: 已有 workflow-gates 规格
- **WHEN** 项目已有 `openspec/specs/workflow-gates/spec.md`，但没有 rulemason 的 requirement
- **THEN** init 不修改该文件，在汇报中写明需由 `/rulemason` 合并

#### Scenario: 已有等价的 workflow-gates requirement
- **WHEN** 项目规格里已有以「Apply 后自动精简」开头的 requirement，并引用 `.rulemason/rules/workflow-gates.md`
- **THEN** init 不修改该文件，也不提示合并

#### Scenario: 英文命令表表头
- **WHEN** `AGENTS.md` 已有表头为 `| Name | Command |` 的命令表
- **THEN** init 不再插入自动识别的命令表

#### Scenario: defineConfig 写法的 ESLint 配置
- **WHEN** `web/eslint.config.js` 写 `export default defineConfig([`，没有引入基础规则
- **THEN** init 计划在该文件加入 `import rulemasonBase from "../.rulemason/lint/eslint-base.mjs"` 与数组第一项 `{ rules: rulemasonBase }`，不报「格式无法自动识别」

#### Scenario: tseslint.config 写法的 ESLint 配置
- **WHEN** ESLint 配置写 `export default tseslint.config(`
- **THEN** init 计划把 `{ rules: rulemasonBase }` 作为第一个参数加入，并加上引入

#### Scenario: 引用指向不存在的基础配置
- **WHEN** `apps/admin-web/eslint.config.js` 从 `../../../.rulekit/lint/eslint-base.mjs` 引入，该文件不存在
- **THEN** init 计划把这条路径改为 `../../.rulemason/lint/eslint-base.mjs`，文件里只保留一条基础规则引入

#### Scenario: 唯一的 Python 目录
- **WHEN** 项目的 Python 文件都在 `apps/api/`（有 `pyproject.toml`、没有 ruff 配置），项目根没有 Python 文件
- **THEN** init 新建 `apps/api/ruff.toml`，继承 `../../.rulemason/lint/ruff-base.toml`，项目根不出现 `ruff.toml`

### Requirement: init 先列计划，一次确认

交互运行时 `init` SHALL 先显示计划摘要：新增文件按规则副本 / skill / 配置 / 入口计数，修改与删除的文件逐个列出，「需要你处理」逐条列出，再写不会触碰的未提交改动数量，提示 `[y/N/d]`；输入 `d` 展开完整清单后再问一次。`--plan` 与 `--json` SHALL 输出完整清单。`.gitignore` 会挡住生成副本（`.rulemason/` 或 skill 副本）时，放行规则（从被忽略的那一级目录起逐级放行，最后放行副本目录及其下全部文件）SHALL 作为「修改」进计划，与其他改动一起确认。`--yes` 跳过确认。写入后 SHALL 只输出 `check` 的第一行、「需要你处理」清单（ESLint 等配置附可粘贴的代码）与下一步，MUST NOT 打印整份报告。标题、路径与待办 SHALL 用启动画面的配色，设置 `NO_COLOR` 时不输出颜色。`init` MUST NOT 提交、推送或修改计划以外的文件。

#### Scenario: 用户拒绝计划
- **WHEN** init 列出计划后用户回答否
- **THEN** 不写任何文件，退出码为 0

#### Scenario: 有未提交改动
- **WHEN** 项目有 5 个与 rulemason 无关的未提交改动
- **THEN** 计划写明「其余 5 个未提交改动不变」，执行后这 5 个文件逐字不变

#### Scenario: 摘要与展开
- **WHEN** 计划要新增 13 个文件、修改 3 个，用户在提示处输入 `d`
- **THEN** 摘要写「新增 13 个文件：规则副本 5、skill 2、配置 6」并逐个列出 3 个修改；输入 `d` 后打印全部 16 个路径，再次出现 `[y/N/d]`

#### Scenario: 收尾只给结论
- **WHEN** 写入完成，`apps/client-web/eslint.config.js` 的格式无法自动改写
- **THEN** 输出「补项目信息：在 AI 工具中运行 /rulemason」一行、「需要你处理」下该文件及要粘贴的 import 与 rules 代码、下一步；不出现识别表与各层状态

#### Scenario: .gitignore 放行进计划
- **WHEN** 项目 `.gitignore` 写着 `.claude/`，用户选了 Claude Code
- **THEN** 计划的「修改」含 `.gitignore`（追加一行说明与 `!.claude/`、`.claude/*`、`!.claude/skills/`、`.claude/skills/*`、`!.claude/skills/rulemason/`、`!.claude/skills/rulemason/**`），确认后写入，`check` 不再报副本被忽略

### Requirement: init 可重复运行，冲突只报告

对已接入且未改动的项目重复运行 `init` SHALL 不产生任何文件改动。遇到无法安全写入的情况（ruff 配置仍写 `select`、无法识别的 ESLint 配置格式、标记块不成对），`init` MUST 跳过该文件并在汇报中说明，不强行改写。`CLAUDE.md` 还没有 `rulemason:claude` 块、`@AGENTS.md` 在全文只出现一次且顶格独占一行（不在代码块里）时，`init` 与 `update` SHALL 用新块替换这一行，不算冲突；其他写法的块外导入（如 `@./AGENTS.md`、缩进或夹在文字里）MUST NOT 修改，照旧报重复导入。

#### Scenario: 第二次运行
- **WHEN** init 成功后立即再次运行 `rulemason init --yes`
- **THEN** 汇报「没有需要改动的文件」，工作区无变化

#### Scenario: ruff 配置写了 select
- **WHEN** 项目 `pyproject.toml` 的 `[tool.ruff.lint]` 写了 `select`
- **THEN** init 不改该文件，汇报写明 `select` 所在的行号与原文、会覆盖基础规则，并给出改为 `extend-select` 或删去该行两种做法，由用户处理

#### Scenario: 卸载后再接入的 CLAUDE.md
- **WHEN** 项目运行过 `rulemason remove`，`CLAUDE.md` 是「`@AGENTS.md`」一行加一段项目自己的说明，之后运行 `rulemason init --tools claude --yes`
- **THEN** 那一行被 `rulemason:claude` 块替换，块内第一行是 `@AGENTS.md`，全文只导入一次 `AGENTS.md`，项目自己的说明逐字不变，「需要你处理」里没有重复导入

#### Scenario: 块外导入写法不同
- **WHEN** `CLAUDE.md` 块外写的是 `@./AGENTS.md`，没有 `rulemason:claude` 块，运行 `rulemason init --tools claude --yes`
- **THEN** 新块照常写入，`@./AGENTS.md` 那一行不变，汇报报出块外重复导入，请用户删去块外那一行

#### Scenario: 代码块里的示例
- **WHEN** `CLAUDE.md` 只在 ``` 代码块里写了一行 `@AGENTS.md` 作为示例，运行 `rulemason init --tools claude --yes`
- **THEN** 代码块逐字不变，新块加在文末，不报重复导入（代码块里的导入不生效）

### Requirement: update 刷新副本

`rulemason update` SHALL 用当前安装的版本刷新 rulemason 自己管的文件（`.rulemason/` 副本、skill 副本、已有的标记块与 `.rulemason.yaml`），MUST NOT 提问选工具。缺的配置（ruff / ESLint 继承、基础 rules、workflow-gates 规格、缺的标记块）SHALL 按 `init` 的规则补齐：先列计划，交互确认或带 `--yes` 才写；非交互且没有 `--yes` 时 MUST NOT 修改，只列为「待补齐」。`update` SHALL 删除清单记录过、不再生成且未改的旧副本，改过的只报告；被手改的副本与块 SHALL 列出。`update` MUST NOT 修改标记块以外的命令表、红线或判断层文件。项目没有 `openspec/` 时，`update` 结尾 SHALL 写明方案检查点未启用及补齐方法。

#### Scenario: 升级共享规则
- **WHEN** 用户升级到 rulemason 新版本后在项目运行 `rulemason update`
- **THEN** `.rulemason/rules/` 与 skill 副本变为新版本内容，`.rulemason.yaml` 记录新版本，`AGENTS.md` 标记块以外的内容不变

#### Scenario: 副本被手改
- **WHEN** 有人手改了 `.rulemason/rules/code-style.md` 后运行 update
- **THEN** 该文件恢复为共享版本，汇报列出它被覆盖

#### Scenario: 旧格式项目运行 update
- **WHEN** 在只有 `.rulekit.yaml` 的项目运行 `rulemason update`
- **THEN** 与没有任何清单的项目相同：报告「先运行 rulemason init」并以非 0 退出，不写任何文件，不提迁移

#### Scenario: 补齐缺的 ruff 继承
- **WHEN** 已接入项目新加了 Python 代码、还没有 ruff 配置，运行 `rulemason update --yes`
- **THEN** 新建继承 `.rulemason/lint/ruff-base.toml` 的 ruff 配置，汇报列出该文件

#### Scenario: 非交互且没有 --yes
- **WHEN** 同样的项目在非交互环境运行 `rulemason update`
- **THEN** 副本照常刷新，ruff 配置不写，汇报列出「待补齐」及运行 `rulemason update --yes`

#### Scenario: 清理旧模板副本
- **WHEN** 从 0.6.x 升级的项目有 `.claude/skills/rulemason/templates/` 下未改动的 3 个模板副本，运行 `rulemason update`
- **THEN** 这 3 个文件与空目录被删除，`.rulemason.yaml` 不再记录它们

#### Scenario: 没有 OpenSpec 的项目运行 update
- **WHEN** 项目没有 `openspec/`，运行 `rulemason update`
- **THEN** 输出最后写明「方案检查点未启用：安装 OpenSpec 并 openspec init 后再运行 rulemason update」，退出码为 0

### Requirement: check 只读检查并以退出码报告

`rulemason check` SHALL 只读，不要求 git，输出识别表、各层状态、巡检结果与下一步。以下任一情况 MUST 以非 0 退出：已选工具入口缺失、生成副本与 `.rulemason.yaml` 记录的校验值不符、标记块与当前模板不一致、项目在 git 仓库里而生成副本被 `.gitignore` 忽略、ruff 或 ESLint 未继承 `.rulemason/lint/` 或引用的基础配置不存在、本机版本应生成的副本与清单记录不一致。只有版本号落后、副本内容相同时 SHALL 报告，MUST NOT 因此非 0 退出。判断层未启用 MUST NOT 被报告为缺，SHALL 显示「可选，未启用」与启用条件；条件已满足而本机没有 key 时 SHALL 提示运行 `rulemason key` 并附申请地址。没有 `openspec/` 的项目 MUST NOT 因缺方案写法规则与检查点规格而非 0 退出，识别表的 openspec 一行 SHALL 写明方案检查点未启用。巡检 MUST NOT 含「旧接入方式」与「旧名残留」两项。

#### Scenario: CI 中运行
- **WHEN** 项目 CI 安装 rulemason 后运行 `rulemason check`，有人手改了 `.rulemason/` 中的副本
- **THEN** 输出被改的文件，退出码非 0

#### Scenario: 一切一致
- **WHEN** 在刚完成 init 的项目运行 `rulemason check`
- **THEN** 各项写「一致」，退出码为 0

#### Scenario: rulekit 仓库自身
- **WHEN** 在 rulemason 仓库根目录运行 `rulemason check`
- **THEN** 按直接引用 `rules/` 的方式检查，不报告「判断引擎副本」或「缺少 `.rulemason/`」

#### Scenario: 副本被 .gitignore 忽略
- **WHEN** 项目的 `.gitignore` 整体忽略 `.claude/`，已选 Claude Code
- **THEN** `rulemason check` 列出被忽略的 skill 副本，退出码非 0

#### Scenario: 尚未迁移的 rulekit 项目
- **WHEN** 在只有 `.rulekit.yaml` 的项目运行 `rulemason check`
- **THEN** 与没有任何清单的项目相同：第一行提示「接入：运行 rulemason init」，退出码非 0，不提迁移

#### Scenario: 判断层未启用
- **WHEN** 已接入且补完项目信息的项目没有 `openspec/judgments.yaml`，已归档 2 个 change
- **THEN** 判断显示「可选，未启用（需要 git 与至少 3 个已归档 change；还差 1 个）」，不列入缺失，下一步为「日常巡检」，退出码为 0

#### Scenario: 条件满足但没有 key
- **WHEN** 项目已归档 3 个 change、没有 `openspec/judgments.yaml`，本机没有 key
- **THEN** 判断显示「可选，未启用（条件已满足；本机未配置 key：运行 rulemason key，申请地址 https://typesafe.ai/ ）」，退出码不受影响

#### Scenario: 副本内容落后
- **WHEN** 项目记录 0.8.4，本机 0.8.5 改了 `rules/code-style.md`，项目未运行 update
- **THEN** 生成副本一层列出「副本与本机版本应生成的不一致」，退出码非 0

#### Scenario: 启用判断后副本要补文案语气
- **WHEN** 版本未变，项目新增 `openspec/judgments.yaml`，清单里没有 `copy-voice.md` 副本
- **THEN** 生成副本一层列出「副本与本机版本应生成的不一致」，下一步为 `rulemason update`

#### Scenario: 只有版本号落后
- **WHEN** 项目记录 0.8.4，本机 0.8.5 生成的副本与记录的校验值完全相同
- **THEN** 退出码为 0，第一行附一句版本号落后、副本内容相同

#### Scenario: lint 引用的文件不存在
- **WHEN** ESLint 配置引用的 `eslint-base.mjs` 路径不存在
- **THEN** lint 继承一层单独列出「引用的基础配置不存在」及该路径，退出码非 0

### Requirement: 项目根按最近的 .rulemason.yaml 确定

`rulemason init`、`update`、`check`、`remove` SHALL 从当前目录往上找最近的 `.rulemason.yaml`，以它所在目录为项目根；向上查找 MUST NOT 越过当前目录所在 git 仓库的根目录。找不到时 SHALL 以当前目录为项目根，MUST NOT 退到 git 仓库根；`check` 与 `update` SHALL 报告「先运行 rulemason init」并写明判断出的项目根。找不到清单、项目根就是当前目录（没有显式给出别的路径）、且当前目录在 git 仓库里而不是仓库根时，`init` 的计划与 `update` 的提示 SHALL 写明仓库根以及接入整个仓库的做法（到仓库根运行，或 `rulemason init <仓库根>`），`check` 的识别表 SHALL 写明仓库根。`rulemason init <path>` 显式给出路径时 SHALL 以该路径为项目根，不再向上查找。

#### Scenario: 在已接入项目的子目录运行
- **WHEN** 在已接入项目的 `app/` 子目录运行 `rulemason check`
- **THEN** 以项目根目录检查，结果与在项目根运行相同，不提示「先运行 rulemason init」

#### Scenario: 在子目录运行 init
- **WHEN** 在一个尚未接入的 git 仓库的 `web/src/` 目录运行 `rulemason init --tools claude --yes`
- **THEN** 在 `web/src/` 接入，仓库根不出现 `.rulemason.yaml` 或 `.rulemason/`；输出写明「当前目录在 git 仓库 <仓库根> 里；要接入整个仓库，到仓库根运行，或运行 rulemason init <仓库根>」

#### Scenario: 工作区仓库下的新目录
- **WHEN** 工作区目录是一个装着多个项目的 git 仓库，在其下新建的、自己还不是 git 仓库的 `rm-test/` 里运行 `rulemason init`，同意代跑 `openspec init`
- **THEN** rulemason 与 `openspec init` 都写在 `rm-test/`，工作区目录里不出现任何新文件；计划写明工作区的仓库根

#### Scenario: 工作区里的独立仓库
- **WHEN** 工作区根目录已接入（有 `.rulemason.yaml`），在其中一个独立 git 仓库 `app-a/` 里运行 `rulemason check`
- **THEN** 不向上找到工作区的 `.rulemason.yaml`，报告 `app-a/` 尚未接入，提示「先运行 rulemason init」

#### Scenario: 在未接入仓库的子目录运行 check
- **WHEN** 在一个尚未接入的 git 仓库的 `web/` 目录运行 `rulemason check`
- **THEN** 识别表的项目根写 `web/`，另起一行写所在 git 仓库根；第一行为「接入：运行 rulemason init」

#### Scenario: 显式给出路径
- **WHEN** 运行 `rulemason init packages/web --tools claude --yes`
- **THEN** 以 `packages/web/` 为项目根接入，不向上查找；当前目录不是项目根，不提示所在 git 仓库根

### Requirement: 子仓库、子项目与第三方目录不属于本项目

列项目文件时，以下子目录 SHALL 视为不属于本项目、整个跳过：含 `.git` 的子目录（另一个 git 仓库，含子模块）、含 `.rulemason.yaml` 的子目录（另一个 rulemason 项目）、名为 `bower_components`、`uni_modules`、`third_party`、`jspm_packages`、`Pods` 的目录，以及含 Composer 的 `autoload.php` 或 Go 的 `modules.txt` 的 `vendor` 目录（第三方代码；没有这些标记的 `vendor` 属于项目自己）。项目在 git 仓库里与不在 git 仓库里时，跳过的结果 MUST 相同。`openspec/changes/` 下的方案草稿与原型 SHALL 静默跳过，不列入「跳过」。被跳过的目录 MUST NOT 参与语言与包管理识别、lint 继承与判断引擎副本的检查，也 MUST NOT 被 `init` 或 `update` 写入。

#### Scenario: 多仓库工作区
- **WHEN** 工作区根目录没有 git、已接入，下面有 3 个独立 git 仓库，各自有 ruff 或 ESLint 配置
- **THEN** check 不要求这 3 个仓库的配置继承基础规则，识别表「跳过」一行列出它们为「另一个仓库」，lint 继承不因它们报缺

#### Scenario: 第三方目录里的 lint 配置
- **WHEN** 项目里有 `static/bower_components/jquery/src/.eslintrc.json`
- **THEN** check 不报它没有引入基础规则，识别表列出 `static/bower_components` 为「第三方目录」，前端目录里也不出现它

#### Scenario: 项目自己的 vendor 目录
- **WHEN** 项目的 `frontend/vendor/` 里只有自己的图片与脚本，没有 `autoload.php` 或 `modules.txt`
- **THEN** 它照常属于本项目，不出现在「跳过」里

#### Scenario: 仓库里的子项目
- **WHEN** 已接入仓库的 `packages/web/` 自己有 `.rulemason.yaml`
- **THEN** 在仓库根运行 check 时不检查 `packages/web/` 下的文件，识别表列出它为「另一个 rulemason 项目」

#### Scenario: 有没有 git 结果一致
- **WHEN** 同一个目录结构（没有被 `.gitignore` 忽略的文件）分别在 git 仓库里与不在 git 仓库里运行 check
- **THEN** 两次的「跳过」一行相同

#### Scenario: 方案里的原型
- **WHEN** `openspec/changes/add-x/prototype/package.json` 依赖 react，没有 ESLint 配置
- **THEN** 前端目录与「React 目录缺少 ESLint」都不出现它，「跳过」一行也不列它

### Requirement: 识别表列出被跳过的目录

`check` 的识别表 SHALL 用「项目根」一行写明判断出的项目根，用「跳过」一行列出被跳过的目录与原因（另一个仓库、另一个 rulemason 项目、第三方目录）；多于 10 个时 SHALL 只列前 10 个并写明总数，没有时写「—」。被跳过的目录 MUST NOT 被报告为「缺」。

#### Scenario: 跳过的目录很多
- **WHEN** 工作区下有 12 个独立仓库
- **THEN** 「跳过」一行列出前 10 个，并写「等共 12 个」

#### Scenario: 没有跳过的目录
- **WHEN** 一个仓库一个项目、没有子仓库与第三方目录
- **THEN** 「跳过」一行写「—」

### Requirement: check 第一行给结论与下一步

`rulemason check` 输出的第一行 SHALL 是结论与下一步要做的事，下一步 SHALL 按原因给出具体命令或动作，同时有多个原因时按以下顺序取第一个：清单无效 → 先修正清单；尚未接入 → `rulemason init`；生成副本被 `.gitignore` 忽略 → 修改 `.gitignore` 放行 `skills/rulemason/`；副本或标记块与模板不一致、副本与本机应生成的不一致、入口缺失、配置待补齐 → `rulemason update`；接入只剩 update 改不了的 lint 项 → 第一行写明手动修改的文件，具体行号、原文与做法写在报告里；项目信息待补 → `/rulemason`。只有版本号落后时第一行 SHALL 附一句，不改变下一步。阶段名 SHALL 使用：接入、补项目信息、日常巡检；判断相关为可选的「整理判断规则」「启用判断」。`next.code` MUST NOT 再出现 `legacy`、`migrate`、`fix_residue`。

#### Scenario: 刚接入的项目
- **WHEN** 刚运行完 `rulemason init`，项目简介与红线待补
- **THEN** 第一行写「补项目信息：在 AI 工具中运行 /rulemason」

#### Scenario: 副本被忽略
- **WHEN** skill 副本被 `.gitignore` 忽略
- **THEN** 第一行的下一步是修改 `.gitignore` 放行 `skills/rulemason/`，而不是 `rulemason update`

#### Scenario: 一切就绪
- **WHEN** 项目接入完整、项目信息已补、没有任何偏离
- **THEN** 第一行写「日常巡检：一切一致」，退出码为 0

#### Scenario: 只剩手动 lint 项
- **WHEN** 接入只剩 `apps/client-web/eslint.config.js` 一项，其写法 update 无法自动改
- **THEN** 第一行写「接入：手动修改 apps/client-web/eslint.config.js」，报告的「接入 lint 继承」下列出要加的引入与数组项，第一行不写「运行 rulemason update」

#### Scenario: 能沿继承链补齐时不算手动项
- **WHEN** 接入只剩 `ruff.toml` 继承项目内 `config/ruff-shared.toml`、末端尚未接上基础配置
- **THEN** 第一行的下一步是「运行 rulemason update」

#### Scenario: 只有版本号落后
- **WHEN** 项目一切一致，记录 0.8.4，本机 0.8.5 生成的副本内容相同
- **THEN** 第一行写「日常巡检：一切一致」并附「版本号落后（0.8.4 → 0.8.5），副本内容相同」

### Requirement: check 校验标记块内容

`.rulemason.yaml` 记录的版本与本机安装版本相同时，`rulemason check` SHALL 把 `AGENTS.md`、`CLAUDE.md` 中各 rulemason 标记块的内容与当前模板生成的内容比较；不同即报告「与当前模板不一致」（被手改，或项目新增了语言），SHALL 列出文件与块名并以非 0 退出。版本不同时 MUST NOT 报告为手改，由「版本落后」说明。`rulemason update` 恢复被手改的块时 SHALL 在汇报中列出。

#### Scenario: 手改了 code-style 块
- **WHEN** 版本一致的项目里，有人改了 `AGENTS.md` 中 `rulemason:code-style` 块的一行
- **THEN** check 报告 `AGENTS.md` 的 `code-style` 块与当前模板不一致，退出码非 0；运行 `rulemason update` 后该块恢复，汇报列出它被覆盖

#### Scenario: 升级后块内容变化
- **WHEN** 项目记录 0.6.1、本机是更新的版本，块内容与新模板不同
- **THEN** check 只报告版本落后，不报告块被手改

### Requirement: rulemason key 配置 Jev 的 key

`rulemason key` SHALL 交互提示输入 key，输入不回显；写入 `~/.config/rulemason/env` 的 `TYPESAFE_API_KEY` 一行，保留文件里的其他设置；支持 POSIX 权限的平台上目录权限 SHALL 为 700、文件为 600，且写文件不跟随符号链接；没有这些能力的平台（Windows）SHALL 照常写入，汇报 MUST NOT 声称权限为 600，改为说明文件在当前用户目录下。输入的 key 去掉首尾空白后 SHALL 只含可打印 ASCII 且不含空白，否则 MUST NOT 写入，以非 0 退出并说明原因；含控制字符 `0x16`（按 Ctrl+V 未粘贴）时 SHALL 提示改用右键或 Ctrl+Shift+V 粘贴。命令 MUST NOT 接受从命令行参数或标准输入管道传入 key；非交互环境 SHALL 报错退出并说明需在终端里运行。写入后 SHALL 写明文件位置，MUST NOT 打印 key。

#### Scenario: 第一次配置
- **WHEN** 本机没有 `~/.config/rulemason/env`，在终端运行 `rulemason key` 并输入 key
- **THEN** 生成该文件（权限 600，目录 700），内容含 `TYPESAFE_API_KEY=<输入的值>`，屏幕上不出现 key

#### Scenario: 更新已有的 key
- **WHEN** 文件里已有 `TYPESAFE_API_KEY=旧值` 与 `JUDGE_PROVIDER=jev`
- **THEN** 只替换 `TYPESAFE_API_KEY` 一行，`JUDGE_PROVIDER=jev` 保留

#### Scenario: 非交互运行
- **WHEN** 在没有终端的环境（如 AI 工具或 CI）运行 `rulemason key`
- **THEN** 不写任何文件，提示在终端里运行，退出码非 0

#### Scenario: Windows 上配置
- **WHEN** 在 Windows 终端运行 `rulemason key` 并输入 key
- **THEN** 写入 `%USERPROFILE%\.config\rulemason\env`，不报 `O_NOFOLLOW` 错误；汇报写明文件位置与「在当前用户目录下」，不写「权限 600」

#### Scenario: 按 Ctrl+V 没有粘贴
- **WHEN** 在 Windows 旧控制台的输入提示处按 Ctrl+V，读到的只有控制字符 `0x16`
- **THEN** 不写 key 文件，以非 0 退出，提示 key 含不可打印字符、请用右键或 Ctrl+Shift+V 粘贴后重新运行 `rulemason key`

#### Scenario: key 中间有空格
- **WHEN** 输入的 key 中间夹着一个空格
- **THEN** 不写 key 文件，以非 0 退出，说明 key 不能含空白

### Requirement: check --json 输出结构化结果

`rulemason check --json` SHALL 向标准输出写一个 JSON 对象，不输出其他文字，退出码与文字版相同。对象 SHALL 含：`schema`（格式版本，当前为 1）、`root`（项目根）、`next`（`stage` 阶段名、`action` 下一步文字、`code` 稳定的动作代码）、`facts`（识别表，名称到值）、`layers`（各层名称到缺失项列表）、`findings`（巡检名称到偏离列表）、`exit_code`、`text`（与文字版完全相同的报告全文）。`code` SHALL 取以下之一：`legacy`、`fix_manifest`、`migrate`、`init`、`fix_gitignore`、`fix_residue`、`update`、`fill_project_info`、`upgrade_machine`、`upgrade_copies`、`none`。键名 MUST 为英文；值沿用文字版的中文。

#### Scenario: 刚接入的项目
- **WHEN** 在刚完成 `rulemason init` 的项目运行 `rulemason check --json`
- **THEN** 输出可被 JSON 解析，`next` 为 `{"stage": "补项目信息", "action": "在 AI 工具中运行 /rulemason", "code": "fill_project_info"}`，`exit_code` 为 0，`text` 与 `rulemason check` 的输出相同

#### Scenario: 副本被忽略
- **WHEN** skill 副本被 `.gitignore` 忽略，运行 `rulemason check --json`
- **THEN** `next.code` 为 `fix_gitignore`，退出码与 `exit_code` 都非 0

### Requirement: init --plan 只列计划不写入

`rulemason init --plan` SHALL 按 `init` 的同一套规则算出文件计划（含取消工具的删除、补齐配置），打印后以 0 退出；MUST NOT 写入或删除任何文件、MUST NOT 提问、MUST NOT 运行 `openspec init`，在非交互环境也可运行。没带 `--tools` 时 SHALL 用清单记录的工具，没有清单则按项目已有的工具目录推断。项目没有 `openspec/` 时，计划 SHALL 写明「将先运行 openspec init」。预检不通过时 SHALL 照常报告并以对应的非 0 退出码退出。

#### Scenario: AI 会话里先看计划
- **WHEN** 在非交互环境、尚未接入的项目运行 `rulemason init --plan`
- **THEN** 打印将新增的文件清单，退出码为 0，项目中没有任何文件变化

#### Scenario: 迁移计划的 JSON
- **WHEN** 在只有 `.rulekit.yaml` 的项目运行 `rulemason init --plan --json`
- **THEN** 与尚未接入的项目相同：`writes` 含 `.rulemason.yaml`，`deletes` 为空、不含 `.rulekit.yaml` 或旧副本，项目中没有任何文件变化

#### Scenario: 没有 openspec
- **WHEN** 在没有 `openspec/` 的目录运行 `rulemason init --plan --json`
- **THEN** `openspec_init` 为 true，不运行 openspec，不创建 `openspec/`

### Requirement: init --plan --json 的字段

`rulemason init --plan --json` SHALL 只输出一个 JSON 对象，含 `root`、`tools`、`writes`（每项 `path` 与 `action`：`add` 或 `modify`）、`deletes`、`overwritten`、`notes`、`untouched_dirty`（不会碰的未提交改动数，没有 git 时为 null）、`openspec_init`（是否需要先运行 openspec init）。`init` 带 `--json` 而不带 `--plan` 时 SHALL 报错退出，MUST NOT 写入任何文件。

#### Scenario: --json 不配 --plan
- **WHEN** 运行 `rulemason init --json` 或 `rulemason update --json`
- **THEN** 报错提示应配合 `--plan` / `--dry-run`，以非 0 退出，项目中没有任何文件变化

#### Scenario: 新增与修改区分
- **WHEN** 项目已有 `AGENTS.md`、还没有 `.rulemason/`，运行 `rulemason init --plan --json`
- **THEN** `AGENTS.md` 的 `action` 为 `modify`，`.rulemason/rules/code-style.md` 的 `action` 为 `add`

### Requirement: update --dry-run 只列计划不写入

`rulemason update --dry-run` SHALL 算出管理计划与补齐计划并打印，以 0 退出，MUST NOT 写入或删除任何文件、MUST NOT 提问。加 `--json` 时 SHALL 输出 JSON 对象，含 `root`、`managed`（`writes`、`deletes`、`overwritten`）、`fill`（补齐计划要写的文件）、`notes`。预检不通过（没有清单、仍是 rulekit 0.5 格式等）时 SHALL 照常报告并以非 0 退出。`update` 带 `--json` 而不带 `--dry-run` 时 SHALL 报错退出，MUST NOT 写入任何文件。

#### Scenario: 升级前先看
- **WHEN** 清单版本落后、缺 ruff 配置的项目运行 `rulemason update --dry-run --json`
- **THEN** `managed.writes` 含要刷新的副本与清单，`fill` 含 ruff 配置，项目中没有任何文件变化

### Requirement: 补齐 OpenSpec operations 提示

`init` 与 `update` 的补齐计划 SHALL 在项目 `openspec/config.yaml` 没有 `operations` 段时，把 `operations` 基础版追加到文末，其余内容逐字保留；已有 `operations` 段时 MUST NOT 修改它。`rulemason check` SHALL 在巡检「检查点提示与基础版的差异」中列出缺少的段或基础条目，MUST NOT 因此以非 0 退出。rulemason 源码仓库中条目引用 `rules/workflow-gates.md`，其他项目引用 `.rulemason/rules/workflow-gates.md`。

#### Scenario: 新接入
- **WHEN** 在 `openspec/config.yaml` 没有 `operations` 的项目运行 `rulemason init --tools claude --yes`
- **THEN** config.yaml 文末多出 `operations.apply.guidance` 与 `operations.archive.guidance`，`context` 与 `rules` 不变，`openspec instructions apply` 的 `operationGuidance` 含这些条目

#### Scenario: 已有 operations
- **WHEN** 项目 config.yaml 已有自己写的 `operations.apply.guidance`，缺少基础条目
- **THEN** `init` 与 `update` 不修改该段；`rulemason check` 在「检查点提示与基础版的差异」列出缺少的条目，退出码不受影响

#### Scenario: 已接入项目升级
- **WHEN** 0.7.1 接入的项目升级后运行 `rulemason update`
- **THEN** 补齐计划列出 `openspec/config.yaml`，确认或 `--yes` 后写入；未写入时 `rulemason check` 报告差异，退出码为 0

### Requirement: 项目配置写错时给可读提示

`rulemason check` 读取 `openspec/config.yaml`、`openspec/judgments.yaml` 或 `openspec/copy-lexicon.yaml` 时，文件不是合法 YAML、顶层类型不对，或 `judgments.yaml` 有一条不是带 `id` 的映射，SHALL 输出「rulemason check 失败：」加文件路径与原因（解析失败时含行号），以非 0 退出，MUST NOT 打印 Python traceback。`rulemason init` 写入完成后汇报用的 check 因此失败时，SHALL 照常列出本次改动的文件与下一步，并说明 check 未完成的原因，以 0 退出。

#### Scenario: config.yaml 语法错误
- **WHEN** 已接入项目的 `openspec/config.yaml` 第 2 行写成 `context: a: b`，运行 `rulemason check`
- **THEN** 输出「rulemason check 失败：openspec/config.yaml 不是合法的 YAML（第 2 行：…）」，退出码非 0，没有 traceback

#### Scenario: 顶层类型不对
- **WHEN** `openspec/config.yaml` 的内容是一个列表，运行 `rulemason check --json`
- **THEN** 输出说明该文件顶层应是映射，退出码非 0，没有 traceback

#### Scenario: init 写完后汇报失败
- **WHEN** 项目 `openspec/judgments.yaml` 不合法，运行 `rulemason init --tools claude --yes`
- **THEN** 文件照计划写入，输出列出本次改动的文件、「check 未完成」及原因与下一步，退出码为 0

#### Scenario: 判断规则缺 id
- **WHEN** `openspec/judgments.yaml` 第 2 条没有 `id`，运行 `rulemason check`
- **THEN** 输出「rulemason check 失败：openspec/judgments.yaml 第 2 条不是带 id 的映射」，退出码非 0，没有 traceback

### Requirement: 按项目语言引用 React 落法

某个 `package.json` 的 `dependencies`、`devDependencies` 或 `peerDependencies` 含 `react` 时，所在目录 SHALL 视为 React 目录。项目有 React 目录时，`init` 与 `update` 写的标记块和工具入口 SHALL 引用 `.rulemason/rules/react.md`，没有时 MUST NOT 引用；已有 OpenCode 配置缺少应引用的落法时，补齐计划 SHALL 追加到其唯一的 instructions 数组末尾，无法安全追加时只提示；识别表的前端目录 SHALL 只列依赖含界面框架（react、vue、svelte、@angular/core、preact、solid-js、next、nuxt）或同目录有 index.html 的目录，并标出 React。`rulemason check` SHALL 在巡检「React 目录缺少 ESLint」中列出本身及上级目录都没有 ESLint 配置的 React 目录，MUST NOT 因此以非 0 退出。

#### Scenario: React 项目
- **WHEN** `web/package.json` 依赖 `react`，运行 `rulemason init --tools claude,opencode --yes`
- **THEN** `AGENTS.md` 的 Code style 块、`CLAUDE.md` 的 rulemason 块与 `opencode.jsonc` 的 instructions 都含 `.rulemason/rules/react.md`

#### Scenario: 已有 OpenCode 配置
- **WHEN** 项目 `.opencode/opencode.jsonc` 的 instructions 没有 `react.md`，升级后运行 `rulemason update --yes`
- **THEN** `react.md` 追加在数组末尾，其余内容不变，check 的工具入口一层齐全

#### Scenario: 没有 React
- **WHEN** 项目只有 Python 与不依赖 react 的 `package.json`
- **THEN** 标记块与入口都不出现 `react.md`

#### Scenario: React 目录没有 ESLint
- **WHEN** 项目乙的 `studio/package.json` 依赖 react，`studio/` 与项目根都没有 ESLint 配置
- **THEN** `rulemason check` 在「React 目录缺少 ESLint」列出 `studio`，退出码不因此改变

#### Scenario: 工作区根与后端的 package.json
- **WHEN** 项目根的 `package.json` 只有工作区与工具依赖，`apps/api/package.json` 也没有界面框架，`apps/web/package.json` 依赖 vue
- **THEN** 识别表前端目录只列 `apps/web`

#### Scenario: 不用框架的网页前端
- **WHEN** `frontend/package.json` 只依赖 vite 与 typescript，`frontend/index.html` 存在
- **THEN** 识别表前端目录列出 `frontend`，不标 React

### Requirement: remove 卸载 rulemason

`rulemason remove` SHALL 先列计划，确认或 `--yes` 后才写，`--plan` 只列计划。计划 SHALL 删除清单记录且未被手改的副本与 skill、`.rulemason.yaml`、AGENTS.md 与 CLAUDE.md 的 rulemason 标记块、与模板相同的 OpenCode 配置或其中指向 `.rulemason/` 的条目、与追加时相同的 `operations` 段。手改过或无法安全修改的项 MUST 保留并列出；已成为项目内容的部分 MUST NOT 删除，只列在汇报里。源码仓库、rulekit 0.5 项目或没有清单时 SHALL 停下，不写任何文件。

#### Scenario: 卸载刚接入的项目
- **WHEN** 在刚运行 `rulemason init --tools claude,opencode --yes` 的项目运行 `rulemason remove --yes`
- **THEN** `.rulemason/`、skill 副本、`.rulemason.yaml` 与生成的 `opencode.jsonc` 都被删除，`CLAUDE.md` 只剩 `@AGENTS.md` 一行，AGENTS.md 没有 rulemason 标记块，`openspec/config.yaml` 没有 `operations`，项目的其他文件不变

#### Scenario: 只看计划
- **WHEN** 在非交互环境运行 `rulemason remove --plan`
- **THEN** 打印删除、修改与保留清单，退出码为 0，项目中没有任何文件变化

#### Scenario: 副本被手改
- **WHEN** `.rulemason/rules/code-style.md` 被手改后运行 `rulemason remove --yes`
- **THEN** 该文件保留，汇报中列出，其余照常删除

### Requirement: remove 保持 lint 可用

ruff 或 ESLint 配置仍引用 `.rulemason/lint/` 下的副本时，`rulemason remove` SHALL 把被引用的副本移到项目根的 `lint/` 目录，并把各配置中的引用改为指向新位置的相对路径，使 lint 结果不变。`lint/` 中已有同名而内容不同的文件时 SHALL 停下，不写任何文件。

#### Scenario: Python 项目卸载后 ruff 照常
- **WHEN** 项目 `ruff.toml` 写着 `extend = ".rulemason/lint/ruff-base.toml"`，运行 `rulemason remove --yes`
- **THEN** `lint/ruff-base.toml` 内容与原副本相同，`ruff.toml` 改为 `extend = "lint/ruff-base.toml"`，`.rulemason/` 不再存在

#### Scenario: 继承链末端引用副本
- **WHEN** `ruff.toml` 继承 `config/ruff-shared.toml`，后者写着 `extend = "../.rulemason/lint/ruff-base.toml"`，运行 `rulemason remove --yes`
- **THEN** `config/ruff-shared.toml` 改为 `extend = "../lint/ruff-base.toml"`，`ruff.toml` 逐字不变，`lint/ruff-base.toml` 与原副本相同

#### Scenario: 子目录里的 ESLint 配置
- **WHEN** `web/eslint.config.mjs` 写着 `import rulemasonBase from "../.rulemason/lint/eslint-base.mjs"`
- **THEN** 卸载后改为 `"../lint/eslint-base.mjs"`，`lint/eslint-base.mjs` 与原副本相同

#### Scenario: 目标已被占用
- **WHEN** 项目已有内容不同的 `lint/ruff-base.toml`
- **THEN** `rulemason remove` 说明冲突并以非 0 退出，项目中没有任何文件变化

### Requirement: 交互运行时显示启动画面

标准输入与标准输出都是终端时，`rulemason init`（未带 `--plan`、`--json`、`--yes`）SHALL 在预检之前显示启动画面。画面含半格像素图标（一匹奔马背上骑着一只兔，10 行、26 列）、一行产品名 `rulemason` 与版本号、口号「让 AI 写的代码，读起来像人写的。」，并说明本次会做什么、先列出计划确认后才写入。终端放得下整张卡时，图标 SHALL 在左、文字在右，并画静态圆角框。启动画面 MUST NOT 等待输入、MUST NOT 播放动画，MUST NOT 显示块字母字标与「只管三件事」；其余子命令与非交互运行 MUST NOT 显示。

#### Scenario: 交互运行 init

- **WHEN** 用户在终端运行 `rulemason init`
- **THEN** 先显示启动画面与本次说明，再进入预检与工具选择

#### Scenario: 图标在字标上方

- **WHEN** 用户在放得下整张卡的 UTF-8 终端运行 `rulemason init`
- **THEN** 启动画面有静态圆角框，图标在左侧且每行不超过 26 列，右侧是 `rulemason` 与版本号、口号和本次说明，含「让 AI 写的代码，读起来像人写的。」、「这次会选工具，放好规则和入口」、「补齐 lint 与方案写法。」与「先列出计划，你确认后才写入。」，没有块字母字标，没有「只管三件事」

#### Scenario: 带参数或非交互

- **WHEN** 运行 `rulemason init --plan`、`rulemason init --tools claude --yes`，或输出被重定向
- **THEN** 不显示启动画面，输出与改动前相同

### Requirement: 不带参数运行显示常用命令

在交互终端不带任何参数运行 `rulemason` SHALL 显示启动画面与常用命令（`init`、`check`、`update`、`result-check`、`key`、`--help`），每行中文说明在左、命令在右，以 0 退出。非交互环境不带参数运行 MUST 保持原有的用法报错与退出码 2。

#### Scenario: 终端里只敲 rulemason

- **WHEN** 用户在终端运行 `rulemason`
- **THEN** 显示启动画面与常用命令，说明「接入项目」在左、`rulemason init` 在右，其中有一行 `rulemason key` 与说明「配置本机 Jev 密钥」，退出码 0

#### Scenario: 脚本里不带参数

- **WHEN** 脚本以非交互方式运行 `rulemason`
- **THEN** 打印用法报错，退出码 2

### Requirement: 推送 tag 发布到 PyPI

公开仓库推送 `v<版本>` tag 时，CI SHALL 依次运行 ruff 与测试、核对 tag 与包版本一致、构建并经 Trusted Publishing 发布到 PyPI；任一步失败 MUST 不发布。发布流程 MUST NOT 使用存放在仓库或 CI 密钥里的 PyPI token。

#### Scenario: 正常发布
- **WHEN** 包版本为 0.8.0，推送 tag `v0.8.0`
- **THEN** 测试通过后 PyPI 出现 `rulemason 0.8.0`，`uv tool install rulemason==0.8.0` 可安装

#### Scenario: 版本对不上
- **WHEN** 包版本仍为 0.7.8，推送 tag `v0.8.0`
- **THEN** 工作流在发布前失败，PyPI 不出现新版本

### Requirement: check 识别 CI 中钉的版本

`rulemason check` 的识别表 SHALL 列出 CI 工作流里安装或检出 rulemason 时钉的版本，识别 `rulemason==<版本>`、`git+https://github.com/rulemason/rulemason@<ref>` 与 `repository: rulemason/rulemason` 加 `ref:` 三种写法；匹配到的版本引用含 `$`（如命令替换或环境变量）时 SHALL 显示「`<工作流文件>` 按变量安装」。CI 引用了其他来源或没有钉版本时 SHALL 显示「有，未引用 rulemason」。

#### Scenario: PyPI 钉版本
- **WHEN** 项目 CI 写着 `uv tool install rulemason==0.8.0`
- **THEN** 识别表的 CI 一行显示该工作流文件钉 `0.8.0`

#### Scenario: 按变量从清单读取版本
- **WHEN** 项目 `.github/workflows/ci.yml` 写着 `uv tool install "rulemason==$(sed -n 's/^rulemason: *//p' .rulemason.yaml)"`
- **THEN** 识别表的 CI 一行显示 `.github/workflows/ci.yml 按变量安装`

#### Scenario: 其他来源
- **WHEN** 项目 CI 从公开仓库以外的 git 地址安装，如 `uv tool install git+https://github.com/<其他账号>/rulekit@v0.7.8`
- **THEN** CI 一行显示「有，未引用 rulemason」

### Requirement: init 预填项目信息

`init` 新建 `AGENTS.md` 时 SHALL 预填项目简介：取项目根 README 第一段正文（跳过标题、徽章、空行，以及语言切换、导航这类只有链接与分隔符的行），截到两句以内；没有 README 或第一段不是文字时保留「待 /rulemason 补充」占位。红线一节 SHALL 写「暂无」。「本项目样板与豁免」与命令表的「自动识别，请确认」MUST 保留，使 `check` 的下一步仍指向 `/rulemason`。已有的 `AGENTS.md` MUST NOT 被改写简介或红线。

#### Scenario: 有 README 的新项目
- **WHEN** 项目 README 第一段写着「章法是一个给书法爱好者的字帖检索站，按书家与作品浏览单字。它只收录公有领域作品。」
- **THEN** 新建的 `AGENTS.md` 简介为这两句，红线一节为「暂无」，命令表仍带「自动识别，请确认」

#### Scenario: 没有 README
- **WHEN** 项目没有 README 文件
- **THEN** 简介保留「待 /rulemason 补充」占位，红线仍写「暂无」

#### Scenario: 已有 AGENTS.md
- **WHEN** 项目已有自己写的 `AGENTS.md`，简介是一句别的话
- **THEN** init 只补标记块，简介与红线原样保留

#### Scenario: README 开头是语言切换行
- **WHEN** README 标题下第一段是「中文 · [English](https://example.com/README.en.md)」，下一段是「章法是一个字帖检索站。」
- **THEN** 新建的 `AGENTS.md` 简介为「章法是一个字帖检索站。」，不是「中文 · English」

#### Scenario: 正文里带链接
- **WHEN** README 第一段是「本工具是 [OpenSpec](https://example.com) 的配套检查器，给 AI 编码用。」
- **THEN** 简介取这一段，链接不影响判断

### Requirement: init 结尾引导配置 key

交互运行且未带 `--yes` 时，写入完成后：项目已满足判断条件（在 git 里且已归档至少 3 个 change）、判断未启用时，本机没有 key 则 `init` SHALL 问一句是否现在配置 Jev 的 key，附申请地址 https://typesafe.ai/ ，回答是则进入与 `rulemason key` 相同的不回显输入，否则提示以后运行 `rulemason key`；本机已有 key 则 SHALL 只输出一行：条件已满足，判断审 OpenSpec 方案、界面文案与直接改动的说明，要启用时在 AI 工具中运行 `/rulemason` 并说明要启用判断。条件未满足时 SHALL 只提示一行启用条件。`--yes`、`--plan` 或非交互运行 MUST NOT 提问或输出这些说明。`init` MUST NOT 接受或打印 key。

#### Scenario: 条件满足且没有 key
- **WHEN** 项目已归档 3 个 change、本机没有 key，在终端运行 `rulemason init` 并写入完成
- **THEN** 结尾问「现在配置 Jev 的 key 吗」并附申请地址；回答 y 后进入不回显输入，写入 `~/.config/rulemason/env`

#### Scenario: 条件未满足
- **WHEN** 项目只归档了 1 个 change，本机没有 key
- **THEN** 结尾只提示「判断功能需要至少 3 个已归档 change；满足后运行 rulemason key」，不提问

#### Scenario: 已有 key 或非交互
- **WHEN** 本机已有 key，或运行 `rulemason init --tools claude --yes`
- **THEN** 结尾不出现任何关于 key 的提问

#### Scenario: 已有 key、条件满足、未启用
- **WHEN** 项目已归档 60 个 change、没有 `openspec/judgments.yaml`、本机已有 key，在终端运行 `rulemason init` 并写入完成
- **THEN** 结尾多一行：判断条件已满足，判断审 OpenSpec 方案、界面文案与直接改动的说明，要启用在 AI 工具中运行 `/rulemason` 并说明要启用判断；不提问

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

### Requirement: README 提供英文简版

仓库根目录 SHALL 有 `README.en.md`：用英文写明工具做什么、安装方法与常用命令，开头 MUST 说明命令行界面与规则正文都是中文。`README.md` 顶部 SHALL 有指向它的链接，链接 MUST 用 GitHub 完整网址，使其在 PyPI 页面上同样可用。`README.md`「常用命令」表中的每条命令 MUST 出现在 `README.en.md` 中。包简介 SHALL 中英并列。

#### Scenario: 在 PyPI 页面点 English
- **WHEN** 读者在 PyPI 的 rulemason 页面点 README 顶部的 English 链接
- **THEN** 打开 GitHub 上的 `README.en.md`，而不是 PyPI 上的死链

#### Scenario: 英文读者装之前就知道界面是中文
- **WHEN** 英文读者读 `README.en.md`
- **THEN** 第一屏就读到命令行输出与规则正文是中文的说明

#### Scenario: 新增常用命令后忘了改英文版
- **WHEN** `README.md` 的常用命令表新增 `rulemason foo`，`README.en.md` 没有提到它
- **THEN** 测试失败，指出缺少 `rulemason foo`

### Requirement: 识别旧位置的基础配置副本

ruff 的 `extend` 或 ESLint 的引入指向项目内另一份同名基础配置（`ruff-base.toml` 或 `eslint-base.mjs`，不在 `.rulemason/lint/` 下）时，该文件内容与 `.rulemason/lint/` 下的副本相同，`init` 与 `update` SHALL 把路径改为指向项目内副本，作为一条「修改」进计划，并提示旧文件已无人引用、可以删除；MUST NOT 代为删除。内容不同时 MUST NOT 修改，按「改不了的 lint 项写明怎么改」报告。这一判断 SHALL 先于沿继承链处理。

#### Scenario: 卸载后再接入
- **WHEN** 项目运行过 `rulemason remove`，`ruff.toml` 写 `extend = "lint/ruff-base.toml"`，之后运行 `rulemason init --yes`
- **THEN** `ruff.toml` 改为 `extend = ".rulemason/lint/ruff-base.toml"`，汇报写明 `lint/ruff-base.toml` 已无人引用、可以删除，「需要你处理」里没有 ruff 项，`lint/ruff-base.toml` 仍在

#### Scenario: 旧副本被改过
- **WHEN** `ruff.toml` 继承 `lint/ruff-base.toml`，其内容与 `.rulemason/lint/ruff-base.toml` 不同
- **THEN** 不改任何文件，说明写明先运行 `diff lint/ruff-base.toml .rulemason/lint/ruff-base.toml` 看差异、把要保留的设置写进 `ruff.toml`、把 `ruff.toml` 该行改为继承 `.rulemason/lint/ruff-base.toml`，最后运行 `rulemason update`

#### Scenario: check 的口径
- **WHEN** 接入只剩 `ruff.toml` 继承内容相同的 `lint/ruff-base.toml`
- **THEN** check 报该配置继承的是旧位置的基础配置副本，第一行的下一步是「运行 rulemason update」

#### Scenario: ESLint 引入旧位置副本
- **WHEN** `apps/admin-web/eslint.config.js` 只从 `../../lint/eslint-base.mjs` 引入，该文件与 `.rulemason/lint/eslint-base.mjs` 内容相同
- **THEN** init 计划把这条路径改为 `../../.rulemason/lint/eslint-base.mjs`，文件里只保留一条基础规则引入

### Requirement: check 报 ESLint 重复引入基础规则

一份 ESLint 配置既引入了 `.rulemason/lint/eslint-base.mjs`，又引入了其他位置的同名基础规则时，`check` SHALL 在「接入 lint 继承」报「重复引入基础规则」并以非 0 退出；`init` 与 `update` MUST NOT 自动删除任一引入，说明 SHALL 写明旧引入所在行号与原文，以及配置里使用它的那一项所在行号与原文，删去这两处后运行 `rulemason check`。

#### Scenario: 同时引入两份
- **WHEN** `apps/admin-web/eslint.config.js` 第 2 行从 `../../lint/eslint-base.mjs` 引入 `legacyBase`，第 3 行从 `../../.rulemason/lint/eslint-base.mjs` 引入 `rulemasonBase`，第 9 行是 `{ rules: legacyBase },`
- **THEN** check 报该文件重复引入基础规则并以非 0 退出，说明写明删去第 2 行与第 9 行，`init --yes` 不修改该文件

### Requirement: ruff 沿继承链接上基础配置

ruff 配置已用 `extend` 继承了别的配置、但没有接上 `.rulemason/lint/ruff-base.toml` 时，`init` 与 `update` SHALL 沿 `extend` 找到继承链末端那份配置（相对路径按所在配置文件的目录解析），在末端配置里加入继承项目内基础配置的一行，作为一条「修改」进计划。链上原有的 `extend` MUST 保持不变。末端在项目外、读不出、链上有循环或任一配置写了 `select` 时 MUST NOT 修改，按「改不了的 lint 项写明怎么改」报告。

#### Scenario: 两层继承
- **WHEN** 项目 `ruff.toml` 写 `extend = "config/ruff-shared.toml"`，该文件存在且没有 `extend` 与 `select`
- **THEN** init 计划的「修改」含 `config/ruff-shared.toml`，写入后它继承 `../.rulemason/lint/ruff-base.toml`，`ruff.toml` 逐字不变，「需要你处理」里没有这一项

#### Scenario: 三层继承
- **WHEN** `ruff.toml` 继承 `a.toml`，`a.toml` 继承 `b.toml`，`b.toml` 没有 `extend`
- **THEN** 只有 `b.toml` 被加入继承基础配置的一行

#### Scenario: 两份配置共用末端
- **WHEN** `apps/api/ruff.toml` 与 `apps/worker/ruff.toml` 都继承项目根的 `ruff-common.toml`
- **THEN** 计划只修改 `ruff-common.toml` 一次，两份子配置都不改

#### Scenario: 继承链有循环
- **WHEN** `a.toml` 继承 `b.toml`，`b.toml` 又继承 `a.toml`
- **THEN** init 不修改任何 ruff 配置，在「需要你处理」写明循环经过的文件

#### Scenario: 已接上时不再改
- **WHEN** 继承链末端已继承 `.rulemason/lint/ruff-base.toml`，再次运行 `rulemason update --yes`
- **THEN** 计划中没有任何 ruff 配置

### Requirement: check 沿继承链判断 ruff 是否接上

`check` 判断一份 ruff 配置是否接上基础配置时 SHALL 沿 `extend` 查整条继承链：链上任一配置继承了项目内的 `ruff-base.toml` 副本即为接上；判断 `select` 时 SHALL 同样查整条链。链上配置指向不存在的文件时 SHALL 报「引用的基础配置不存在」或继承链中断，并写明是哪一份配置的哪个引用。

#### Scenario: 末端接上即为接上
- **WHEN** `ruff.toml` 继承 `config/ruff-shared.toml`，后者继承 `../.rulemason/lint/ruff-base.toml`
- **THEN** check 的「接入 lint 继承」没有问题，退出码不受 ruff 影响

#### Scenario: 链上的 select
- **WHEN** `ruff.toml` 继承 `config/ruff-shared.toml`，后者写了 `select`
- **THEN** check 报 `config/ruff-shared.toml` 写了 `select` 会覆盖基础规则，并以非 0 退出

### Requirement: 改不了的 lint 项写明怎么改

`init`、`update` 与 `check` 报告改不了的 lint 项时，SHALL 先写一行摘要（文件与原因），再分行写：要改的文件与行号、该行原文、可选做法（每种做法写出改后的原文）、改完运行的命令。覆盖：ruff 配置写了 `select`（做法为改成 `extend-select` 或删去该行）、继承链走到项目外（做法为把该行改成继承项目内副本，并提醒把需要的设置复制进项目）、继承链循环、旧位置副本被改过、ESLint 重复引入、ESLint 配置格式认不出。说明 MUST NOT 给出用 `sed` 等命令直接改文件的一行命令。

#### Scenario: ruff.toml 写了 select
- **WHEN** 项目 `ruff.toml` 第 3 行是 `select = ["E", "F"]`，运行 `rulemason init --yes`
- **THEN** 「需要你处理」写明 `ruff.toml` 第 3 行与原文 `select = ["E", "F"]`，列出「改为 `extend-select = ["E", "F"]`」与「删去这一行」两种做法，最后写「改完运行：rulemason update」

#### Scenario: 继承了项目外的配置
- **WHEN** `ruff.toml` 第 1 行是 `extend = "~/configs/ruff.toml"`
- **THEN** 说明写明 `ruff.toml` 第 1 行与原文、改后的原文 `extend = ".rulemason/lint/ruff-base.toml"`，提醒把 `~/configs/ruff.toml` 里需要的设置复制进 `ruff.toml`，并写「改完运行：rulemason update」

#### Scenario: ESLint 配置格式认不出
- **WHEN** `web/eslint.config.js` 不是认得出的三种导出写法
- **THEN** 说明写明在该文件第一条 `import` 之前加入的引入原文，以及加到导出配置数组第一项的 `{ rules: rulemasonBase },`

#### Scenario: 老格式 .eslintrc
- **WHEN** 项目只有 `web/.eslintrc.json`
- **THEN** 说明写明 rulemason 只接扁平配置，先运行 `npx @eslint/migrate-config web/.eslintrc.json` 生成 `eslint.config.mjs`，再运行 `rulemason update`

### Requirement: 代跑 openspec init 在 Windows 上可用

`init` 代跑 `openspec init` 时 SHALL 用 `shutil.which("openspec")` 找到的完整路径启动命令，使 Windows 上 npm 安装的 `openspec.cmd` 也能运行；找不到命令时照旧只接入「读」层。提示里展示的命令 SHALL 仍写 `openspec init --tools <所选> --language zh-CN`。

#### Scenario: Windows 上的 openspec.cmd
- **WHEN** Windows 上 npm 装的命令是 `C:\Users\<用户>\AppData\Roaming\npm\openspec.cmd`，在没有 `openspec/` 的项目运行 `rulemason init`，用户同意代跑
- **THEN** 以 `openspec.cmd` 的完整路径启动 `openspec init`，不报 `[WinError 2]`，之后继续完成接入

#### Scenario: macOS 与 Linux
- **WHEN** `openspec` 在 PATH 上是普通可执行文件，用户同意代跑
- **THEN** 行为与改动前相同：运行 `openspec init --tools <所选> --language zh-CN`

### Requirement: 控制台不支持颜色时不输出颜色

rulemason 的彩色输出（启动画面、计划摘要、汇报标题与待办）SHALL 只在标准输出是终端、没有设置 `NO_COLOR`、且控制台能显示 ANSI 颜色时出现。Windows 上 SHALL 先尝试为当前控制台开启 ANSI 支持，开启失败时 MUST NOT 输出颜色转义，文字照常输出。其他平台的判断与改动前相同。

#### Scenario: Windows 旧版控制台
- **WHEN** 在不支持 ANSI 的 Windows 控制台运行 `rulemason init`，开启 ANSI 支持失败
- **THEN** 输出里没有 `[38;5;…m` 这类转义，启动画面与计划摘要以无色文字显示

#### Scenario: Windows Terminal
- **WHEN** 在 Windows Terminal 运行 `rulemason init`，开启 ANSI 支持成功
- **THEN** 照常输出颜色

#### Scenario: 设置了 NO_COLOR
- **WHEN** 任意平台设置了 `NO_COLOR` 后运行 `rulemason check`
- **THEN** 不输出颜色，与改动前相同

### Requirement: update 写明补齐计划属于升级

`rulemason update` 与其试运行列出补齐计划时 SHALL 写明这些是写进项目文件的 rulemason 基础配置、升级时与副本一起提交，MUST NOT 只写「你自己的文件」；试运行结尾 SHALL 写明终端里运行 `rulemason update` 会询问是否补齐、非交互环境加 `--yes`，MUST NOT 写成要另加 `--yes` 再运行一遍。

#### Scenario: 补齐计划的说法
- **WHEN** 升级后 `openspec/config.yaml` 缺一条 design 基础条目，运行 `rulemason update --dry-run`
- **THEN** 补齐计划一行写明 `openspec/config.yaml` 将写入 rulemason 基础配置、升级时与副本一起提交；结尾写明终端里运行 `rulemason update` 会询问是否补齐，非交互环境加 `--yes`

#### Scenario: 交互确认后写入
- **WHEN** 在终端运行 `rulemason update`，补齐计划处答 y
- **THEN** 写入后汇报「已补齐」，并提醒补齐改动的文件与副本一起提交

### Requirement: 调用 git 按 UTF-8 读写

rulemason 调用 git 读取输出或传入路径时 SHALL 按 UTF-8 编码，MUST NOT 依赖系统默认编码；在 Windows 中文版（默认 GBK）上，含中文的文件内容与路径 SHALL 与其他平台得到相同结果。

#### Scenario: Windows 上比对文案
- **WHEN** 在 Windows 中文版上，`web/messages/zh.json` 相对 main 只改了 3 条文案，运行 `rulemason judge --copy`
- **THEN** 只检查这 3 条，不出现 `UnicodeDecodeError`，不把整个文件当成新增

#### Scenario: 中文文件名
- **WHEN** 项目里有被 `.gitignore` 忽略的中文文件名，在 Windows 上运行 `rulemason check`
- **THEN** 判断被忽略的文件与 macOS 上结果相同

### Requirement: 启动画面按终端能力降级与配色

设置了 `NO_COLOR` 时启动画面 MUST NOT 输出颜色转义，图标 SHALL 以单一前景色画出。终端宽度小于 60 列、标准输出的编码无法写出块字符，或在 Windows 上既不在 Windows Terminal（没有 `WT_SESSION`）也不在 VS Code 一类终端（没有 `TERM_PROGRAM`）时，MUST 不画图标与圆角框，改为一行「rulemason 版本号」，其余文字照常显示。宽度不小于 60 列且能画出块字符、但放不下整张卡时，图标 SHALL 在文字上方，MUST NOT 画圆角框与块字母字标。有颜色时，图标里的马 SHALL 用天空蓝系的 256 色，兔身 SHALL 用樱粉系的 256 色、兔的阴影深一档，使兔与马的色相分得开，兔身在暗底与浅底终端上都清楚。

#### Scenario: NO_COLOR

- **WHEN** 设置 `NO_COLOR=1` 后在终端运行 `rulemason init`
- **THEN** 启动画面不含 ANSI 颜色转义，图标仍以块字符画出

#### Scenario: 终端太窄

- **WHEN** 终端宽度为 50 列
- **THEN** 不显示图标与圆角框，只显示「rulemason 版本号」与口号及其余文字

#### Scenario: 中等宽度不画框

- **WHEN** 终端能写出块字符，宽度不小于 60 列，但放不下一整张卡
- **THEN** 图标在文字上方，不画圆角框，不画块字母字标，口号与其余文字照常显示

#### Scenario: Windows 旧控制台

- **WHEN** 在 Windows 的 cmd.exe 或 conhost 中的 PowerShell 运行 `rulemason`，没有 `WT_SESSION` 与 `TERM_PROGRAM`
- **THEN** 不画图标与圆角框，只显示「rulemason 版本号」与口号和常用命令

#### Scenario: Windows Terminal

- **WHEN** 在 Windows Terminal 运行 `rulemason`（有 `WT_SESSION`），宽度放得下整张卡
- **THEN** 画图标与圆角框，不画块字母字标

#### Scenario: 马蓝兔粉

- **WHEN** 未设置 `NO_COLOR`，在终端运行 `rulemason`
- **THEN** 马的像素带天空蓝系的 256 色转义，兔身的像素带樱粉系的 256 色转义；同一字符位上下两种颜色时，上像素做前景、下像素做背景画出

### Requirement: 报错标记按终端选字形

`rulemason` 各命令以错误标记开头的报错，SHALL 在 Windows 旧控制台（与启动画面同一判断：在 Windows 上，既没有 `WT_SESSION` 也没有 `TERM_PROGRAM`）用「×」，其他终端用「✗」。标记之后的文字 MUST NOT 因终端而变。

#### Scenario: Windows 旧控制台
- **WHEN** 在 Windows 的 cmd.exe 中运行 `rulemason key`，标准输入不是终端
- **THEN** 输出以「×」开头，说明要在终端里运行

#### Scenario: 其他终端
- **WHEN** 在 macOS 终端里运行 `rulemason judge`，当前目录不在 git 仓库里
- **THEN** 输出以「✗」开头

### Requirement: 计划只在有未提交改动时写数量

`init` 与 `update` 的计划 SHALL 只在计划以外有未提交改动时写「不会碰：其余 N 个未提交改动不变」；数量为 0 时 MUST NOT 写这一行。没有 git 时照旧说明无法统计。

#### Scenario: 没有其他未提交改动
- **WHEN** 工作区干净，运行 `rulemason init --plan`
- **THEN** 计划里没有「其余 0 个未提交改动不变」这一行

#### Scenario: 有其他未提交改动
- **WHEN** 项目有 2 个与 rulemason 无关的未提交改动，运行 `rulemason init --plan`
- **THEN** 计划写明「其余 2 个未提交改动不变」

### Requirement: 没有 uv.lock 的 Python 项目的命令表

`init` 识别命令表时，有 `pyproject.toml`、没有 `uv.lock`、且上层目录没有 `pyproject.toml` 的目录，ruff 一行 SHALL 填 `uvx ruff check .`（不在项目根时前面加 `cd <目录> &&`）；上层已有 `pyproject.toml` 的目录（如 uv workspace 成员）MUST NOT 另加一条。有这样的目录时，测试一行 SHALL 含「待确认：填项目跑测试的命令」，与识别出的其他测试命令并列，MUST NOT 写「无，跳过」。有 `uv.lock` 的目录与前端命令的识别不变。已有命令表的 `AGENTS.md` MUST NOT 被改写。

#### Scenario: 只有 pyproject.toml
- **WHEN** 项目根有 `pyproject.toml` 与 `tests/`，没有 `uv.lock` 与 `package.json`，运行 `rulemason init --yes`
- **THEN** 命令表的 ruff 一行为 `uvx ruff check .`，测试一行为「待确认：填项目跑测试的命令」

#### Scenario: 有 uv.lock
- **WHEN** 项目有 `pyproject.toml`、`uv.lock` 与 `tests/`
- **THEN** 命令表仍为 `uv run ruff check .` 与 `uv run pytest`

#### Scenario: uv workspace 成员
- **WHEN** 项目根有 `pyproject.toml`、`uv.lock` 与 `tests/`，`packages/a/` 有 `pyproject.toml` 没有 `uv.lock`
- **THEN** ruff 一行只有 `uv run ruff check .`，测试一行只有 `uv run pytest`

#### Scenario: 前端测试与没有锁文件的 Python 并存
- **WHEN** `web/package.json` 有 test 脚本，`api/` 有 `pyproject.toml` 没有 `uv.lock`
- **THEN** 测试一行为「`cd web && npm run test`；待确认：填项目跑测试的命令」

### Requirement: OpenCode 项目写明 skill 的叫法

清单的工具里有 OpenCode 时，`init` 收尾的下一步与 `check` 报告在「在 AI 工具中运行 /rulemason」之后 SHALL 另起一行写明：OpenCode 里 skill 不在 `/` 列表，对它说「用 rulemason skill」。`check` 第一行与 `--json` 的 `next` MUST NOT 因此改变；没有 OpenCode 时 MUST NOT 出现这一行。

#### Scenario: 接入了 OpenCode
- **WHEN** 清单工具为 OpenCode 与 Claude Code，项目信息待补，运行 `rulemason check`
- **THEN** 第一行仍是「补项目信息：在 AI 工具中运行 /rulemason」，紧接一行写明 OpenCode 里说「用 rulemason skill」；`check --json` 的 `next` 与原来相同

#### Scenario: 没有 OpenCode
- **WHEN** 清单工具只有 Claude Code，项目信息待补，运行 `rulemason check`
- **THEN** 报告里没有 OpenCode 那一行

### Requirement: 放项目的文件夹给出提示

项目根识别不出语言、且列项目文件时至少有一个子目录因「另一个仓库」或「另一个 rulemason 项目」被跳过时，`init` 的计划 SHALL 在「提示」里加一行，`check` 的识别表 SHALL 加一行「提示」，内容相同：写明被跳过的这些项目，说明这里像是放项目的文件夹，建议到各项目里分别接入；同时改几个项目时，在主要改的项目里打开 AI 工具，再挂上相关项目。只是提示：`init` MUST NOT 因此停下或改变计划，`check` 的退出码与第一行 MUST NOT 因此改变。识别出语言，或没有这类被跳过的子目录时 MUST NOT 出现这一行。

#### Scenario: 在放项目的文件夹里接入
- **WHEN** 文件夹 `A/` 没有代码，下面的 `b/`、`c/` 各是 git 仓库，在 `A/` 运行 `rulemason init --plan`
- **THEN** 计划的「提示」里有一行写明 `b`、`c` 并建议到各项目里分别接入，计划要写的文件与没有这行提示时相同

#### Scenario: 已在文件夹里接入后巡检
- **WHEN** `A/` 已接入，下面的 `b/` 也已接入，在 `A/` 运行 `rulemason check`
- **THEN** 识别表有一行「提示」写明 `b` 与建议，退出码与第一行和没有这行提示时相同

#### Scenario: 有代码的项目里带子仓库
- **WHEN** 项目根有 `pyproject.toml` 与 Python 代码，下面有一个子模块目录 `libs/x/`（含 `.git`），运行 `rulemason check`
- **THEN** 识别表里没有这行提示，「跳过」一行照旧列出 `libs/x`

### Requirement: 清单记录接入日期

`rulemason init` 写入的 `.rulemason.yaml` SHALL 有键 `joined`，值为接入当天的 `YYYY-MM-DD`。已有 `joined` 时 `init` 与 `update` MUST NOT 改它；清单没有 `joined` 时，`update` SHALL 补上：取 git 里第一次加入 `.rulemason.yaml` 的提交日期，没有 git 或没有这条提交时取当天。`joined` 不是 `YYYY-MM-DD` 时 SHALL 按清单无效报出。`check` 的识别表 SHALL 有一行「接入日期」；清单没有 `joined` 时按同样的 git 办法推算并注明「推算」，推算不出来时写「—」。

#### Scenario: 新接入
- **WHEN** 在 2026-11-05 对一个项目运行 `rulemason init --tools claude --yes`
- **THEN** `.rulemason.yaml` 有 `joined: '2026-11-05'`，识别表写「接入日期：2026-11-05」

#### Scenario: 老项目升级时补上
- **WHEN** 项目在 2026-11-02 的提交里加入了 `.rulemason.yaml`、清单没有 `joined`，在 2026-11-06 运行 `rulemason update --yes`
- **THEN** 清单补上 `joined: '2026-11-02'`，不是 `2026-11-06`

#### Scenario: 已有日期不改
- **WHEN** 清单已有 `joined: '2026-10-30'`，再运行 `rulemason init` 或 `rulemason update`
- **THEN** `joined` 仍是 `2026-10-30`

#### Scenario: 日期写坏了
- **WHEN** 用户把清单里的 `joined` 改成 `上周`
- **THEN** `check` 按清单无效报出，写明 `joined` 格式无效

### Requirement: 巡检主规格写法

`rulemason check` 的巡检 SHALL 有一项「主规格写法」：用文本规则检查 `openspec/specs/` 下每份 `spec.md`，按问题类型分组列出能力路径：缺 Purpose 或 Purpose 为空、Purpose 是占位（以 TBD 或 TODO 开头）、Purpose 不足 50 字、用了增量格式标题（`## ADDED|MODIFIED|REMOVED|RENAMED Requirements`）、没有 `## Requirements` 一节、requirement 正文超过 500 字、requirement 没有场景。MUST NOT 调用 `openspec` 命令。这一项 MUST NOT 影响退出码与下一步；没有 `openspec/specs/` 或全部符合时写「一致」。

#### Scenario: 增量格式标题
- **WHEN** `openspec/specs/order-refund/spec.md` 的标题写成 `## ADDED Requirements`
- **THEN** 这一项列出「用了增量格式标题：order-refund」，退出码与下一步不变

#### Scenario: 归档留下的占位
- **WHEN** 两份主规格的 Purpose 是归档时生成的「TBD - created by archiving change …」
- **THEN** 这一项在「Purpose 是占位」后列出这两个能力路径

#### Scenario: 全部符合
- **WHEN** 每份主规格都有 50 字以上的 Purpose、`## Requirements` 一节，每条 requirement 不超过 500 字且至少一个场景
- **THEN** 这一项写「一致」

### Requirement: 巡检 lint 脚本占位

`rulemason check` 的巡检 SHALL 有一项「lint 脚本为占位」：项目文件里每个 `package.json` 的 `scripts.lint` 是空串、`true`、`:`、`exit 0`，或只有一条 `echo` 命令时，SHALL 列出该 `package.json` 的路径与脚本原文。没有 `lint` 脚本的 `package.json` MUST NOT 报出。这一项 MUST NOT 影响退出码与下一步。

#### Scenario: echo 占位
- **WHEN** `packages/ui/package.json` 的 `scripts.lint` 是 `echo "lint placeholder"`
- **THEN** 这一项列出 `packages/ui/package.json` 与原文，退出码与下一步不变

#### Scenario: 真的 lint
- **WHEN** `scripts.lint` 是 `eslint .` 或 `turbo run lint`
- **THEN** 不报出

### Requirement: 识别表写接入后归档数

`rulemason check` 的识别表 SHALL 有一行「接入后归档 change」：日期前缀晚于接入日期的已归档 change 个数（与「最近归档的检查点记录」用同一个接入日期与同一种比较）。接入日期推算不出来时 SHALL 写「—」。`--json` 的 `facts` 里同名的键 SHALL 带同样的值。

#### Scenario: 接入后归档过两个
- **WHEN** 接入日期 `2026-11-02`，已归档 `2026-10-30-a`、`2026-11-02-b`、`2026-11-04-c`、`2026-11-05-d`
- **THEN** 识别表写「接入后归档 change：2」（接入当天的 b 不算）

#### Scenario: 推算不出接入日期
- **WHEN** 清单没有 `joined`，项目不在 git 里
- **THEN** 识别表写「接入后归档 change：—」

### Requirement: 巡检列出做完却未归档的 change

`rulemason check` 的「最近归档的检查点记录」SHALL 同时列出 `openspec/changes/` 下带 `.openspec.yaml` 的直接子目录里，任务已全部勾完且尚未归档的 change。任务以该目录 `tasks.md` 的勾选框计：至少有一个勾选框，且每个框内去掉空白后是 `x` 或 `X`，才算全部完成。没有 `tasks.md`、没有勾选框，或仍有未完成的框，MUST NOT 列出。没有 `verification.md` 时 SHALL 列出「<名>：没有 verification.md」；有该文件时 SHALL 列出「<名>：尚未归档」。这一项 MUST NOT 因此改变退出码或下一步。接入日之后没有归档时，只要列出了这种 change，这一项就 MUST NOT 只写「接入后尚未归档，无记录可查」。

#### Scenario: 勾完了但没有汇报
- **WHEN** 接入日之后没有归档，`openspec/changes/done-without-report/` 的 `tasks.md` 每个勾选框都是 `x`，且没有 `verification.md`
- **THEN** 这一项列出「done-without-report：没有 verification.md」，退出码为 0，下一步仍是「日常巡检：一切一致」，文字里不只是「接入后尚未归档，无记录可查」

#### Scenario: 有汇报但还没归档
- **WHEN** `openspec/changes/done-with-report/` 的任务已全部勾完，且目录里有 `verification.md`
- **THEN** 这一项列出「done-with-report：尚未归档」，退出码与下一步不变

#### Scenario: 还有任务没勾
- **WHEN** 接入日之后没有归档，某个 change 的 `tasks.md` 里还有未勾的框
- **THEN** 不列出这个 change；这一项仍写「接入后尚未归档，无记录可查」

#### Scenario: 没有勾选框
- **WHEN** 某个 change 的 `tasks.md` 只有普通列表，没有勾选框
- **THEN** 不列出这个 change

#### Scenario: 归档缺汇报和未归档的 change 一起列出
- **WHEN** 最近一天的归档里有一个 change 没有 `verification.md`，同时 `openspec/changes/` 里另有一个任务已全部勾完的 change
- **THEN** 这一项同时列出两者

### Requirement: 文案卫生与编码审慎规矩必复制
`init` 与 `update` SHALL 把 `rules/prose-hygiene.md` 与 `rules/agent-coding-caution.md` 复制进 `.rulemason/rules/`（所有接入项目必复制），入口块 SHALL 引用二者并注明阅读场合。清单记录校验值；手改副本时 `check` 非 0。

#### Scenario: Go 项目也拿到两份
- **WHEN** 仅有 `go.mod` 的项目 `rulemason init --yes`
- **THEN** `.rulemason/rules/` 含 `prose-hygiene.md` 与 `agent-coding-caution.md`

### Requirement: result-check 预设种子幂等
`init` 与 `update` SHALL 在 `.rulemason/result-check/` 下种入 `prose-hygiene.hint.json` 与 `prose-hygiene.strict.json`：**仅当目标文件不存在时写入**；已存在则保留用户内容，不得覆盖。这些种子 MUST NOT 进入与共享规则相同的「落后必覆盖」校验集。

#### Scenario: 重复 update 不覆盖种子
- **WHEN** 用户改过 `.rulemason/result-check/prose-hygiene.hint.json` 后再 `rulemason update --yes`
- **THEN** 该文件内容保持用户修改

### Requirement: 产品产物规矩必复制
`init` 与 `update` SHALL 把 `rules/product-artifact-caution.md` 复制进 `.rulemason/rules/`（所有接入项目必复制），入口块 SHALL 引用并注明阅读场合。清单记录校验值；手改副本时 `check` 非 0。

#### Scenario: Go 项目也拿到产品产物规矩
- **WHEN** 仅有 `go.mod` 的项目 `rulemason init --yes`
- **THEN** `.rulemason/rules/` 含 `product-artifact-caution.md`

### Requirement: 可选产物结构提示种子幂等
`init`/`update` SHALL 在 `.rulemason/result-check/` 下种入 `product-artifact.hint.json` 与 `product-artifact.strict.json`：**仅当目标文件不存在时写入**；已存在 MUST NOT 覆盖。种子 MUST NOT 进入落后必覆盖校验集。预设 MUST 默认 hint 语义（严格另文件）；MUST NOT 默认启用「商业成功」类主观规则。`remove` SHALL 删除已知种子文件名（含 prose 与 product-artifact）。MUST NOT 声称 `init`/`update` 本身检查文档正文。

#### Scenario: 重复 update 不覆盖用户产物结构种子
- **WHEN** 用户改过该种子后再 `rulemason update --yes`
- **THEN** 文件内容保持用户修改

#### Scenario: remove 删除产物结构种子
- **WHEN** 已种入 `product-artifact.*.json` 的项目运行 `rulemason remove --yes`
- **THEN** 这些种子文件被删除

### Requirement: check 在判断条件刚满足时提示启用

`rulemason check` 在项目没有 `openspec/judgments.yaml`、启用判断的条件已满足（有 git、已归档至少 3 个 change），且「已归档 change」正好是 3 或「接入后归档 change」正好是 1 时，SHALL 在报告第一行之后给一条启用提示：本机没有 key 时提示运行 `rulemason key` 并给出申请地址；已有 key 时提示在 AI 工具中运行 `/rulemason` 并说明要启用判断。两种提示 SHALL 附一句判断审 OpenSpec 方案、界面文案与直接改动的说明。其余情况 MUST NOT 给这条提示，它也 MUST NOT 改变下一步与退出码。

#### Scenario: 第 3 个归档且没有 key
- **WHEN** 项目有 git，已归档 3 个 change，没有 `openspec/judgments.yaml`，本机未配置 key
- **THEN** 报告第一行之后有一条配置 key 的提示，含申请地址与判断覆盖范围；`next.code` 与退出码不变

#### Scenario: 接入后第一次归档且已有 key
- **WHEN** 接入时已归档 60 个 change，接入后归档了 1 个，没有 `openspec/judgments.yaml`，本机已有 key
- **THEN** 报告第一行之后有一条提示，请在 AI 工具中运行 `/rulemason` 并说明要启用判断，附判断覆盖范围

#### Scenario: 之后不再提示
- **WHEN** 已归档 4 个、接入后归档 2 个，仍未启用判断
- **THEN** 报告里没有这条提示

#### Scenario: 判断已启用
- **WHEN** 项目有 `openspec/judgments.yaml`，接入后归档了 1 个
- **THEN** 报告里没有这条提示

### Requirement: 巡检 CI 缺少的检查

`rulemason check` 的巡检 SHALL 有一项「CI 缺少的检查」，在 `.github/workflows/*.yml` 与 `*.yaml` 的有效执行步骤中静态查找：项目 `AGENTS.md` 命令表 `ruff`、`前端 lint`、`测试` 三行的反引号命令（无命令表且有 Python 代码时查 `ruff`；测试可匹配对应命令或适用的 pytest 调用；写「跳过」或无反引号命令的行不查），以及非源码仓库必查的 `rulemason check`。缺项 SHALL 逐条列出。没有 GitHub Actions 工作流时：存在 `.gitlab-ci.yml` 等其他 CI 配置 SHALL 只作文字说明、不算偏离；没有任何 CI 配置 SHALL 只报一行未配置 CI 工作流。本项 MUST NOT 影响退出码与下一步。

#### Scenario: 工作流漏掉主检查
- **WHEN** 已接入的 Python 与前端混合项目，命令表写有 `uv run ruff check .`、`pnpm run lint` 与 `uv run pytest`，但 `.github/workflows/ci.yml` 只跑了一个局部 `unittest` 脚本
- **THEN** 「CI 缺少的检查」逐条报出缺少 ruff、前端 lint、测试（附命令表原文）与 `rulemason check`，退出码与 `next.code` 不变

#### Scenario: 检查齐全与源码仓库自身
- **WHEN** 在 `rulemason` 源码仓库自身运行 `rulemason check`，其 `.github/workflows/ci.yml` 已含 `ruff` 与 `pytest`
- **THEN** 源码仓库不要求跑 `rulemason check`，「CI 缺少的检查」显示「一致」，退出码为 0

#### Scenario: 没有工作流或使用其他 CI 平台
- **WHEN** 项目没有任何 CI 文件，或只有 `.gitlab-ci.yml` 而没有 `.github/workflows/`
- **THEN** 前者在「CI 缺少的检查」只报一行未配置 CI 工作流；后者在 `findings` 中为空并在文字版说明仅自动巡检 GitHub Actions，两者退出码都不变

同类触发器内合并检查。PR、分支推送与发布 SHALL 分开核对。仅分析可识别的命令及仓库内组合动作。名称、注释、单纯回显和明确禁用的检查 MUST NOT 计为已配置。动态条件和无法静态核实的封装只提示无法确认。

#### Scenario: 发布与日常检查不相互替代
- **WHEN** 发布运行测试而 PR 只在名称、输出或禁用步骤中出现测试
- **THEN** PR 仍列缺项或未启用

#### Scenario: 本地组合动作
- **WHEN** 工作流在本地组合动作中按工作目录运行命令，另一项依赖动态条件
- **THEN** 识别前者，后者注明无法确认，不运行任何命令

### Requirement: 巡检 CI 钉的版本与记录不一致

`rulemason check` 的巡检 SHALL 有一项「CI 钉的版本与记录不一致」：`.github/workflows/` 中每个非「按变量安装」的钉死版本去掉前导 `v` 后，与 `.rulemason.yaml` 的 `rulemason` 字段不同时，SHALL 列出工作流文件、钉死版本与记录版本。按变量安装、未引用 rulemason 或没有有效清单时 MUST NOT 报出。本项 MUST NOT 影响退出码与下一步。

#### Scenario: 升级后工作流忘改版本
- **WHEN** `.rulemason.yaml` 记录 `0.8.30`，而 `.github/workflows/ci.yml` 钉的是 `0.8.29` 或 `v0.8.29`
- **THEN** 「CI 钉的版本与记录不一致」列出该工作流钉的版本与记录版本 `0.8.30`，退出码与下一步不变

#### Scenario: 版本一致或按变量安装
- **WHEN** 工作流钉 `0.8.30`（与记录一致），或采用含 `$` 的按变量安装写法
- **THEN** 「CI 钉的版本与记录不一致」为空（文字版显示「一致」）

### Requirement: update 完成后提示 CI 巡检缺项

`rulemason update`（非 `--dry-run`）写入完成后，若当前项目的「CI 缺少的检查」或「CI 钉的版本与记录不一致」非空，SHALL 在提示中说明检测到 CI 缺项或版本不一致、可在 AI 工具中运行 `/rulemason` 自动核对补齐。两项均无偏离时 MUST NOT 输出该提示；项目没有 `openspec/` 时输出最后一行 MUST 仍为方案检查点未启用说明。

#### Scenario: 升级缺少 CI 门禁的项目
- **WHEN** 已接入项目的 `.github/workflows/ci.yml` 未包含 `ruff`，运行 `rulemason update`
- **THEN** 升级成功退出码为 0，输出提示中包含运行 `/rulemason` 核对补齐 CI 的说明

#### Scenario: CI 已齐全的项目升级
- **WHEN** 项目 CI 已按变量安装且包含命令表的全部确定性检查，运行 `rulemason update`
- **THEN** 输出不出现补齐 CI 的提示

### Requirement: init 与 update 按所选工具合并项目级 Hook
`init` 与 `update` SHALL 为已选工具生成或合并项目级写后 Hook 配置（Claude Code: `.claude/settings.json`；Cursor: `.cursor/hooks.json`；Codex: `.codex/hooks.json`；Antigravity: `.agents/hooks.json`；OpenCode: `.opencode/plugins/rulemason-hook.ts`）。合并时 MUST 保留用户已有条目且幂等不重复添加；现有 JSON 损坏时 MUST 保留原文件并写入提示。选中 Codex 时 MUST 提示用户首次在 `/hooks` 中信任项目 Hook。

#### Scenario: 保留用户已有 Claude Code Hook
- **WHEN** `.claude/settings.json` 已有用户自定义的 `PreToolUse` 或其他 `PostToolUse` Hook 后运行 `rulemason init --tools claude --yes`
- **THEN** 原有条目原样保留，仅新增一条 `rulemason hook --stdin` 条目，再次运行不重复

#### Scenario: 损坏 JSON 不覆盖
- **WHEN** `.cursor/hooks.json` 内容为非法 JSON 后运行 `rulemason update`
- **THEN** 文件不被覆盖，计划 notes 中列出可读提示

#### Scenario: Antigravity 嵌套 hooks 数组
- **WHEN** 为选中 `antigravity` 的项目生成 `.agents/hooks.json`
- **THEN** `rulemason.PostToolUse` 项包含 `matcher` 与嵌套 `hooks` 数组，命令为 `rulemason hook --stdin`

### Requirement: remove 与取消工具干净撤回 rulemason Hook
卸载（`rulemason remove`）或取消某工具时，SHALL 精确移除由 `rulemason` 管理的 Hook 条目（命令为 `rulemason hook --stdin`）。若移除后 JSON 配置为空则删除文件，否则保留用户其余配置。OpenCode 插件文件仅在内容与模板完全一致时删除，否则保留并提示。

#### Scenario: 撤回后保留用户 Hook
- **WHEN** `.claude/settings.json` 同时含用户 Hook 与 `rulemason` Hook，执行 `rulemason remove --yes`
- **THEN** 仅移除 `rulemason` 条目，用户 Hook 原样保留

#### Scenario: 仅含 rulemason Hook 时删除文件
- **WHEN** `.cursor/hooks.json` 仅含 `rulemason` Hook，执行 `rulemason remove --yes`
- **THEN** 删除 `.cursor/hooks.json`

### Requirement: 归档严格校验对照

命令 `rulemason archive-check` SHALL 在项目根运行本机 OpenSpec 主规格严格校验。保存和比较互斥。仅保存到新的项目外文件。通常按规格、位置、级别和消息计数。已知超长警告 SHALL 在可靠时按规格内唯一要求名及正文证据对照。当前严格校验通过才可返回 0，严格失败返回 1，工具异常或无法可靠读取数据返回 2。

#### Scenario: 同数替换与重复项
- **WHEN** 旧问题消失的同时出现同数不同位置、消息或级别的问题
- **THEN** 分别列出新增和已消失，重复项按次数计算

#### Scenario: 相同警告仍在
- **WHEN** 不支持按要求定位的当前问题与旧记录完全相同
- **THEN** 文件摘要未变时列为已有，摘要变化时列为无法确认，两者都保留严格失败

#### Scenario: 缺失数据
- **WHEN** 版本或项目不一致、主规格缺测、基线损坏、工具超时或退出码与报告矛盾
- **THEN** 拒绝作出已通过或已修复结论

#### Scenario: 可定位的长度警告
- **WHEN** 同一份规格里只有其他要求被改动或插入，超长正文未改
- **THEN** 唯一名称和正文证据匹配时仍列已有，另有新超长项单列新增

#### Scenario: 长度变化
- **WHEN** 两侧同名唯一的正文持续超标
- **THEN** 变长列恶化，缩短列改善仍超标，等长改写列无法确认，严格失败仍须停止

#### Scenario: 无可靠定位
- **WHEN** 名称重复、不能可靠解析或使用旧基线
- **THEN** 不用下标推断正文变化，旧基线只沿用原来文件和诊断对照

### Requirement: 归档前整批只读检查

`rulemason archive-check --preflight <名称…>` SHALL 在移动前逐个核对本地活动变更的任务、verification.md 和可选 verification.json，全部满足才返回零。无 JSON 仅核对文字并提示局限，存在异常 JSON 不得退回文字。不得修改文件、执行记录命令或回显原始证据。

#### Scenario: 批量预检
- **WHEN** 至少一项任务不完整、证据异常或目录越界
- **THEN** 列出各项状态并非零退出，不移动任何变更

#### Scenario: 新旧记录并存
- **WHEN** 一项只有写明审查和测试的汇报，另一项结构化记录完整
- **THEN** 预检通过，明确文字核验局限，保留后续严格校验

### Requirement: 归档巡检与单份记录归属一致

巡检 SHALL 核对结构化归档证据归属，列出错放和必需项缺口，不泄漏原始内容，不改变退出码与下一步。

#### Scenario: 混合归档
- **WHEN** 同日有旧记录、正常归档和其他变更的证据
- **THEN** 提示历史局限，单列错放记录，不以 Markdown 掩盖问题

### Requirement: 新建能力在移动前具备用途

归档预检 SHALL 按完整能力路径识别没有主规格且含新增要求的增量。真实的二级 Purpose 章节必须非空、非 TBD 或 TODO 占位且至少 50 个字符。写规格时 SHALL 提示此约束。原有任务、证据及严格校验仍然适用。

#### Scenario: 批内新能力缺少用途
- **WHEN** 后一项的用途缺失、在代码示例中、为占位或不足 50 字
- **THEN** 返回 1，指出变更、能力和原因，整批不移动

#### Scenario: 修改旧能力与合法新规格
- **WHEN** 已有主规格的增量不重复用途，新能力用途达到 50 字，任务和验证均满足
- **THEN** 通过预检，无增量的变更仍按原流程检查

#### Scenario: 路径不可信
- **WHEN** 规格目录或文件为符号链接或输入无法读取
- **THEN** 返回 2，不跟随链接或显示记录正文

### Requirement: 核对测试入口与执行范围

CI 巡检 SHALL 按测试入口、工作目录和明确的测试选择核对。仅查询或收集不能证明执行，范围不明时提示无法确认。明确跳过的行不查，禁止跳过的说明不得隐藏命令。保留只读行为与原有退出码、下一步。

#### Scenario: 跨框架与范围
- **WHEN** 要求 pnpm test 或指定 pytest 目录，工作流仅运行其他框架或目录
- **THEN** 报告缺项，不用局部执行证明全量

#### Scenario: 选项与包装
- **WHEN** 要求完整测试，工作流只收集、查询版本或筛选
- **THEN** 报告缺项或无法确认，保留 Python 模块调用、展示选项与 make test 的兼容

#### Scenario: 跳过说明
- **WHEN** 测试命令注明不允许跳过且无对应步骤
- **THEN** 仍报告缺项

### Requirement: 按触发范围核对 CI 并提示失败处理

巡检 SHALL 分开核对不同事件、明确分支与标签。同范围允许合并，复杂过滤无法判断时给出不确定提示。步骤或任务允许失败、直接的失败回退与 Ruff 忽略退出状态 SHALL 独立提示来源和范围，不将已配置的命令列为缺失。保持只读、退出码和下一步。

#### Scenario: 不同分支
- **WHEN** 两个 PR 工作流分别只在 main 检查 Ruff、在 dev 测试
- **THEN** 分别列出另一项缺口，目标相同可合并

#### Scenario: 过滤与动态条件
- **WHEN** 不同文件路径条件或复杂表达式无法证明覆盖
- **THEN** 提示无法确认，不互相补齐

#### Scenario: 失败被忽略
- **WHEN** 检查有 continue-on-error、失败后执行 true 或 Ruff 使用 --exit-zero
- **THEN** 单列文件、范围、任务或步骤与原因，不声称实际合并结果

### Requirement: 区分 CI 查询、检查与范围变化

巡检 SHALL 将 Ruff 和 rulemason check 的纯查询排除在检查之外。额外选择规则、路径排除或未知配置不能直接证明全量。保留只读、退出码、下一步以及独立的失败处理提示。

#### Scenario: 查询
- **WHEN** 步骤仅打印帮助、文件或配置
- **THEN** 报告缺少相应检查

#### Scenario: 范围变化
- **WHEN** Ruff 相比命令表另选规则或排除路径
- **THEN** 提示无法确认，另有完整检查可补足

#### Scenario: 展示和失败
- **WHEN** 仅修改展示格式、使用 JSON 或允许 Ruff 失败
- **THEN** 保留覆盖判定，允许失败单列提示

### Requirement: 核对 CI 中 pytest 的环境选项

CI 巡检 SHALL 识别 YAML 中 PYTEST_ADDOPTS 的继承和覆盖。只收集不能覆盖必需测试，范围不明提示核实并定位步骤。不得输出环境值或执行表达式，保持退出码和下一步不变。

#### Scenario: 环境改变范围
- **WHEN** 工作流、任务或步骤设置只收集或筛选
- **THEN** 只收集提示缺项，筛选或动态设置无法确认，提供位置及脱敏原因

#### Scenario: 覆盖和隔离
- **WHEN** 子级显式清空或另一步未筛选
- **THEN** 不误伤正常步骤和其他检查，局部覆盖不改变同级任务

#### Scenario: 兼容
- **WHEN** 非空行内赋值、展示参数或组合动作
- **THEN** 行内赋值仍保守处理，展示不影响覆盖，组合动作继承调用环境

### Requirement: 按有效命令表核对 CI

巡检 SHALL 排除围栏和 HTML 注释，按命令表所属标题确定目录和确认状态，兼容无标题独立表。重复冲突和无法判明的内容 SHALL 提示复核并保留确定要求。MUST NOT 改变退出码和下一步。

#### Scenario: 示例与实际要求并存
- **WHEN** 示例带其他目录、待确认标记或跳过行
- **THEN** 仍按真实表格报告缺失的测试

#### Scenario: 冲突与多条命令
- **WHEN** 重复行冲突或单元格含转义管道及其他命令
- **THEN** 保留可确认命令，冲突时提示核对

### Requirement: 识别 CI 管道和简单失败回退

巡检 SHALL 区分已配置的检查和失败处理风险。简单管道按可见的工作流、任务、步骤及直接设置识别 pipefail，无法判断时提示核实。直接回退到打印消息 SHALL 单列失败处理提示。MUST NOT 回显命令参数或环境值，不改退出码和下一步。

#### Scenario: 管道设置
- **WHEN** 上游为必需检查，末端为 cat 或 tee
- **THEN** 明确关闭时提示失败风险，开启时不报该风险，动态 shell 提醒核实

#### Scenario: 简单兜底
- **WHEN** 检查失败后打印消息或显式退出 1
- **THEN** 提示前者，后者不误报。引号内的管道不作运算符
