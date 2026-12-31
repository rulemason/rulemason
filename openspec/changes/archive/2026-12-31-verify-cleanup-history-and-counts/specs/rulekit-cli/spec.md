## MODIFIED Requirements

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
