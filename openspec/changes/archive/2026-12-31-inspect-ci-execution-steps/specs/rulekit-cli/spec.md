## MODIFIED Requirements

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
