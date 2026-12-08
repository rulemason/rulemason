# Proposal

## Why

接入项目的 `ruff`、前端 lint、测试与 `rulemason check` 目前只靠本地 AI 会话按检查点执行；仓库的 CI 若漏掉这些确定性检查，或升级 `.rulemason.yaml` 后忘记同步工作流里的版本号，`rulemason check` 与 `/rulemason` 都不会提醒，新引入的违规可以绕过本地会话直接合入主分支。需要在不阻断现有升级退出码的前提下，把 CI 缺项识别、本地验证与工作流补齐串成自动巡检链路。

## What Changes

- `rulemason check` 识别表在遇到从变量读取版本的安装命令时显示「按变量安装」，并新增「CI 缺少的检查」（覆盖 `ruff`、`前端 lint`、`测试` 与 `rulemason check`，以及无工作流或非 GitHub Actions 的区分提示）和「CI 钉的版本与记录不一致」两项只读巡检，不改变 `exit_code` 与 `next.code`。
- `rulemason update` 写入完成后若项目存在上述 CI 巡检偏离，在提示中说明运行 `/rulemason` 可核对补齐，省去人工单独敲 `rulemason check`。
- `/rulemason` skill 在「补项目信息」收尾验证与「日常巡检」两处核对 CI 工作流原文，先在本地跑通 lint 与测试，再给出从 `.rulemason.yaml` 读取版本的工作流补齐计划，经用户确认后写入并提醒配置分支保护。
- 更新 `README.md` 与 `README.en.md` 的 CI 示例：补齐 lint 与测试步骤，并改为从 `.rulemason.yaml` 读取版本安装 `rulemason`。

## Non-goals

- 不在 `rulemason init` 或 `rulemason update` 中直接生成或改写项目的 CI 工作流文件。
- 不自动解析 GitLab CI 等非 GitHub Actions 工作流的步骤内容，遇到其他平台配置只说明仅自动巡检 GitHub Actions。
- 不调用 GitHub API，不代为修改仓库分支保护规则或密钥设置。
- 不在 PR 上引入 AI 自动代码审查，也不新增关闭本项巡检的配置开关。

## Capabilities

### New Capabilities

（无新增独立能力目录）

### Modified Capabilities

- `rulekit-cli`: 识别表识别按变量安装，新增两项 CI 巡检且不影响退出码，`update` 完成后按巡检结果提示运行 `/rulemason` 补齐 CI。
- `rules-layer-setup`: `/rulemason` 在补项目信息收尾与日常巡检中核对 CI 原文、先在本地跑通检查，并在用户确认后写入工作流补齐计划。

## Impact

- 代码：`src/rulemason/check.py`、`src/rulemason/update.py`
- Skill 与文档：`skills/rulemason/SKILL.md`、`README.md`、`README.en.md`
- 测试：`tests/test_check.py`、`tests/test_update.py`、`tests/test_templates.py`
- 外部依赖与退出码契约：无新增依赖，`rulemason check` 退出码与 `next.code` 保持不变。
