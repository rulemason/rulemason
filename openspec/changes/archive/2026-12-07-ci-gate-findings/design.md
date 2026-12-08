# Design

## Context

动机见 `proposal.md - Why`。本仓库当前与 CI 巡检相关的实现事实如下：

- 工作流扫描与版本提取：`src/rulemason/check.py` 第 353–371 行的 `ci_files` 取 `.github/workflows/*.{yml,yaml}`，`ci_refs` 用 3 条正则匹配 `repository: rulemason/rulemason` + `ref:`、`github.com/rulemason/rulemason@<ref>` 与 `rulemason==<ref>`。当工作流使用命令替换（如 `"rulemason==$(sed ...)"`）时，`([^\s#'"]+)` 会把 `$(sed` 截为版本号。
- 识别表与退出码：`src/rulemason/check.py` 第 409–416 行只把 `ci_refs` 渲染成 `<文件> 钉 <ref>`；第 1172–1187 行 `audit` 写入 `report.findings`，第 1237 行与第 1240–1243 行保证 `findings` 不改变 `next.line`（保持 `日常巡检：一切一致`，见 `tests/test_check.py` 第 221、873 行）和 `exit_code`。
- 命令表结构：`src/rulemason/init.py` 第 385–395 行生成的 `AGENTS.md` 命令表包含 `判断`、`ruff`、`测试`、`前端 lint`、`文案检查` 五行，实际命令置于反引号内，混合项目同一行可用 `；` 并列多条反引号命令，无对应语言时写 `无，跳过`（本仓库自身 `AGENTS.md` 第 55–61 行写 `无前端，跳过`）。
- 升级输出顺序：`src/rulemason/update.py` 第 133–136 行依次输出 `notes`、`tips`（标题为 `提示：`）及无 OpenSpec 时的 `CHECKPOINTS_OFF`；`tests/test_update.py` 第 304 行断言无 OpenSpec 时最后一行必须是 `CHECKPOINTS_OFF`。
- Skill 守卫与文档：`skills/rulemason/SKILL.md` 第 17 行规定日常巡检不改文件、唯一例外是 ruff 与 ESLint 基线计划（`tests/test_templates.py` 第 146 行断言了该句原文）；`README.md` 第 277–291 行与 `README.en.md` 第 278–293 行的 CI 折叠块目前均为手写 `rulemason==<版本>` 且不含 lint 与测试步骤。

## Goals / Non-Goals

**Goals:**

- 用确定性文本粗筛在 `rulemason check` 中发现「CI 缺少的检查」与「CI 钉的版本与记录不一致」，兼容 Python、前端与混合项目，以及 PyPI（无 `v` 前缀）和 GitHub ref（可带 `v` 前缀）两种安装写法。
- 让新项目（首次运行 `/rulemason` 补项目信息）与已接入项目（运行 `rulemason update` 后或日常巡检）无需人工手动敲 `rulemason check` 即可获知 CI 缺项并按确认计划补齐。

**Non-Goals:**

- 不做 YAML AST 级步骤求值或跨文件 reusable workflow 展开；粗筛漏报（如注释命中）与语义核对交由 `/rulemason` 阅读工作流原文完成。
- 不改动 `rulemason check` 文字版第一行 `日常巡检：一切一致` 的既有格式契约。

## Decisions

### 1. 工作流全文文本粗筛 + Skill 读原文语义核对

`check.py` 把 `.github/workflows/*.{yml,yaml}` 全文拼接后做子串匹配；工作流命令是否只跑了局部脚本、是否写了 `continue-on-error: true` 或末尾 `|| true`，由 `/rulemason` 读取工作流原文对照命令表核对。

- 否决的备选方案：在 `check.py` 中用 PyYAML 解析每个 job 的 `steps[].run` 并做 shell 命令语法分析。否决理由：`run` 常含多行脚本、Makefile 封装或复合 action，解析 YAML 仍无法可靠判定命令覆盖范围，反而增加误报与代码复杂度。

### 2. 按命令表三道确定性检查提取反引号命令

从 `AGENTS.md` 命令表的 `ruff`、`前端 lint`、`测试` 三行提取所有反引号内的命令片段（`re.findall(r"`([^`]+)`", cell)`）：
- 该行无反引号命令（如 `无，跳过`、`无前端，跳过`）或仍带 `自动识别，请确认` 未确认时，不按确认命令核对；没有命令表但仓库有 Python 代码时，兜底查 `ruff` 关键词。
- `ruff` 行要求全文出现该反引号命令或 `ruff`；`前端 lint` 行要求全文出现每条反引号命令（若命令形如 `cd dir && pnpm run lint`，取 `&&` 后实际执行的 `pnpm run lint` 或整段命中均可）；`测试` 行要求每条反引号命令（同样兼容 `cd dir && ` 前缀）或 `pytest`（Python 单测常见等价写法）命中。
- 非源码仓库（`not is_source_repo(root)`）额外要求全文出现 `rulemason check`。

- 否决的备选方案：只固定查找 `ruff` 与 `pytest` 两个硬编码词。否决理由：`rulemason` 支持 React / 前端与混合项目，硬编码会漏掉 `pnpm run lint`、`npm test`、`make test` 等项目已确认的命令。

### 3. 无 GitHub Actions 工作流时区分其他平台与完全缺失

当 `ci_files` 为空时，检查仓库是否存在常见非 GitHub CI 配置文件（`.gitlab-ci.yml`、`Jenkinsfile`、`.circleci/config.yml`、`azure-pipelines.yml`）：
- 存在其他平台 CI 文件：`findings` 中「CI 缺少的检查」保持空列表，向 `report.notes["CI 缺少的检查"]` 写入「检测到其他 CI 配置，仅自动巡检 GitHub Actions」，避免对非 GitHub 仓库持续报偏离。
- 没有任何 CI 文件：「CI 缺少的检查」报一行 `未配置 GitHub Actions 工作流（.github/workflows/）`。

- 否决的备选方案：只要没有 `.github/workflows/` 就一律静默不报。否决理由：忘记配 CI 的 GitHub 项目是最常见的漏检场景，静默会让巡检失去提醒作用。

### 4. 按变量安装的识别与版本去 `v` 比较

在 `ci_refs` 中放宽 `rulemason==` 与 `@` 的匹配以识别引号内带 `$` 的动态版本（如 `"rulemason==$(sed ...)"` 或 `rulemason==${{ ... }}`）：只要捕获到的版本片段含 `$`，统一记为按变量安装，识别表渲染为 `<文件> 按变量安装`，并在「CI 钉的版本与记录不一致」中跳过。其余钉死版本用 `ref.removeprefix("v") != str(recorded)` 与 `.rulemason.yaml` 的 `rulemason` 字段比较（清单无效或无记录时不报）。

- 否决的备选方案：在 `check.py` 中对 `$(sed ...)` 执行子进程求值。否决理由：`check` 是只读静态检查，决不能执行工作流里的任意 shell 片段。

### 5. `update` 经 `tips` 提示 CI 缺项，Skill 在补项目信息与日常巡检两处衔接

- `update.py` 在写入完成后（非 `--dry-run`）调用 `check` 的两项 CI 巡检函数；任一项非空时，在 `tips` 末尾追加一句 `检测到 CI 缺少检查项或钉死版本不一致：在 AI 工具中运行 /rulemason 可核对并补齐工作流`。因为 `tips` 在 `CHECKPOINTS_OFF` 之前打印，不会破坏无 OpenSpec 项目最后一行的契约。
- `skills/rulemason/SKILL.md`：在「不可违反」的「巡检只报告」例外中加入「补齐 CI 工作流计划」；在「3. 日常巡检」下新增「核对与补齐 CI」小节（读原文核对 → 本地先跑通命令表 lint 与测试 → 给出从 `.rulemason.yaml` 读版本的工作流计划，确认后只写该工作流文件 → 汇报提醒分支保护）；并在「2. 补项目信息」第 6 步本地验证通过后引用同一小节顺带询问是否补齐 CI。

- 否决的备选方案：由 `rulemason init` 或 `rulemason update` 直接生成 `.github/workflows/ci.yml`。否决理由：各项目的触发分支、Python / Node 版本矩阵、子目录结构和已有工作流各不相同，命令行硬写容易破坏现有流水线。

## Estimated File Changes

| 文件 | 改动说明 | 估计改动行数 |
|---|---|---|
| `src/rulemason/check.py` | `ci_refs` 动态版本识别、识别表展示、命令表提取与两项 CI 巡检函数 | +65 行 |
| `src/rulemason/update.py` | 写入完成后检测 CI 巡检偏离并追加 `tips` 提示 | +10 行 |
| `skills/rulemason/SKILL.md` | 例外条款更新、「补项目信息」衔接、「日常巡检」核对与补齐 CI 小节 | +20 行 |
| `README.md` | 「放进 CI」示例补齐 lint、测试与从 `.rulemason.yaml` 读版本 | +12 行 |
| `README.en.md` | 英文版「CI」折叠块同步更新 | +12 行 |
| `tests/test_check.py` | 按变量安装识别、两项 CI 巡检（含混合仓、其他 CI、源码仓）单测 | +95 行 |
| `tests/test_update.py` | `update` 完成后提示 CI 缺项与无偏离静默测试 | +25 行 |
| `tests/test_templates.py` | 更新第 146 行例外原文断言，新增 Skill 补齐 CI 与双语 README CI 片段断言 | +20 行 |

## Risks / Trade-offs

- [工作流注释或未启用 job 中出现关键词导致 `check` 粗筛漏报] → `/rulemason` 核对阶段会直接读取工作流全文与命令表比对，指出注释、局部命令或 `continue-on-error: true`。
- [项目 CI 用自定义 Makefile 或脚本包装了测试命令导致 `check` 误报缺项] → 两项巡检均不影响 `exit_code` 与 `next.code`，不会卡住 CI 或升级；`/rulemason` 读原文后可如实说明已由包装脚本覆盖。
- [既有违规未清理就直接写入 CI 工作流导致首个 PR 立刻红灯] → `SKILL.md` 强制要求先在本地跑通命令表的 lint 与测试，未通过时只列问题或走基线，不输出工作流写入计划。
- [工作流合入后仓库未配置分支保护，红灯仍可合并] → `SKILL.md` 在完成汇报中列出需设为合并前必过的 job 名称，提醒仓库管理员配置，不代改外部仓库设置。

## Migration Plan

1. **上线顺序**：先在 `src/rulemason/check.py` 与 `src/rulemason/update.py` 实现巡检和升级提示，再更新 `skills/rulemason/SKILL.md`、`README.md`、`README.en.md` 及三份测试文件；在本仓库跑通 `uv run ruff check .`、`uv run pytest` 与本仓自身的 `rulemason check` 后发布补丁版本；已接入项目执行 `uv tool upgrade rulemason` 与 `rulemason update` 后即可看到提示并用 `/rulemason` 补齐工作流。
2. **回滚方式**：本次不修改 `.rulemason.yaml` 数据结构与 `exit_code` 契约；若新巡检在接入项目中误报过多，回退本提交并发布新补丁版本（或客户端重装上一版本 `uv tool install --force rulemason==<上一版本>`）即可恢复，已由用户确认写进各项目 `.github/workflows/` 的文件无需连带回滚。
