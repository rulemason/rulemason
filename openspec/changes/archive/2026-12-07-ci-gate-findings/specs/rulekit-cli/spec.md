# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: 巡检 CI 缺少的检查

`rulemason check` 的巡检 SHALL 有一项「CI 缺少的检查」，在 `.github/workflows/*.yml` 与 `*.yaml` 全文中查找：项目 `AGENTS.md` 命令表 `ruff`、`前端 lint`、`测试` 三行的反引号命令（无命令表且有 Python 代码时查 `ruff`；`测试` 行命令或 `pytest` 任一出现即算覆盖；写「跳过」或无反引号命令的行不查），以及非源码仓库必查的 `rulemason check`。缺项 SHALL 逐条列出。没有 GitHub Actions 工作流时：存在 `.gitlab-ci.yml` 等其他 CI 配置 SHALL 只作文字说明、不算偏离；没有任何 CI 配置 SHALL 只报一行未配置 CI 工作流。本项 MUST NOT 影响退出码与下一步。

#### Scenario: 工作流漏掉主检查
- **WHEN** 已接入的 Python 与前端混合项目，命令表写有 `uv run ruff check .`、`pnpm run lint` 与 `uv run pytest`，但 `.github/workflows/ci.yml` 只跑了一个局部 `unittest` 脚本
- **THEN** 「CI 缺少的检查」逐条报出缺少 ruff、前端 lint、测试（附命令表原文）与 `rulemason check`，退出码与 `next.code` 不变

#### Scenario: 检查齐全与源码仓库自身
- **WHEN** 在 `rulemason` 源码仓库自身运行 `rulemason check`，其 `.github/workflows/ci.yml` 已含 `ruff` 与 `pytest`
- **THEN** 源码仓库不要求跑 `rulemason check`，「CI 缺少的检查」显示「一致」，退出码为 0

#### Scenario: 没有工作流或使用其他 CI 平台
- **WHEN** 项目没有任何 CI 文件，或只有 `.gitlab-ci.yml` 而没有 `.github/workflows/`
- **THEN** 前者在「CI 缺少的检查」只报一行未配置 CI 工作流；后者在 `findings` 中为空并在文字版说明仅自动巡检 GitHub Actions，两者退出码都不变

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
