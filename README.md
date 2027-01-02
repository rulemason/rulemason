[![rulemason：让 AI 写的代码，读起来像人写的。](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/banner.gif)](https://rulemason.com/)

# rulemason

**让 AI 写的代码，读起来像人写的。**

[官网](https://rulemason.com/) · 中文 · [English](https://github.com/rulemason/rulemason/blob/main/README.en.md) · [版本记录](https://github.com/rulemason/rulemason/releases)

[![PyPI](https://img.shields.io/pypi/v/rulemason)](https://pypi.org/project/rulemason/)
[![CI](https://github.com/rulemason/rulemason/actions/workflows/ci.yml/badge.svg)](https://github.com/rulemason/rulemason/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.11-blue)](https://pypi.org/project/rulemason/)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/rulemason/rulemason/blob/main/LICENSE)

[三步上手](#三步上手) · [用和不用的区别](#用和不用差在哪) · [怎么工作](#怎么工作) · [一次真实整理](#一次真实整理) · [常见问题](#常见问题)

rulemason 把编码规则、写后检查和交付前的审查步骤放进项目。Claude Code、Cursor、Codex、OpenCode 和 Antigravity 可共用一份规则。项目的红线和测试命令由你确认。

## 现在要做什么

先在终端运行 `uv tool install rulemason`。已有安装可用 `uv tool upgrade rulemason` 升级。以下终端命令在项目根目录运行。

| 任务 | 在哪里运行 | 下一步 |
| --- | --- | --- |
| 首次接入 | 终端 · `rulemason init --plan` | 预览后运行 `rulemason init`，选工具、确认写入，再在 AI 工具中运行 `/rulemason` |
| 检查接入状态（只读） | 终端 · `rulemason check` | 按提示核对规则和工具入口。CI 用 `rulemason check --json` 读取 `next.code` |
| 更新项目副本 | 终端 · `rulemason update --dry-run` | 看清计划后运行 `rulemason update`，再巡检 |
| 整理已有代码 | AI 工具 · `/rulemason cleanup` | 省略模块名只诊断。选定模块后先看计划，确认范围再改，最后由你提交 |

### 怎么看清理结果

只简化了测试函数，生产代码的超限数就不该下降。用 [0.8.69 的对照示例](https://rulemason.com/#cleanup) 看三种容易误判的变化。生产清理先看 `productionUsable`。包含测试时分组看，文件有增删时只比较配对文件。提交变化后，只有按固定参数核验过的隔离 Ruff 记录才可能复用。取证步骤见[进阶](#进阶)。

### 接入后你会得到

写完文件后，已配置的 Hook 会按文件类型做快速检查。收尾时，AI 按检查点精简改动、安排独立审查，并运行项目自己的 lint 和测试。接入不会代你提交或推送。

## 三步上手

需要 [uv](https://docs.astral.sh/uv/)，Python 3.11 或更高。方案和代码的关卡需要 [OpenSpec](https://github.com/Fission-AI/OpenSpec)（`npm install -g @fission-ai/openspec@latest`）；没装也能先只接入规矩和 lint，装好后运行 `rulemason update` 补齐。

```bash
uv tool install rulemason    # 1. 每台机器装一次
rulemason init               # 2. 在项目根目录运行：勾选你用的 AI 工具，看一眼计划，确认后写入
```

默认接入当前目录。目录不对时写成 `rulemason init <项目根>`。终端不能提问时要同时带上工具和确认：`rulemason init --tools claude,cursor --yes`。工具 id 是 `opencode`、`claude`、`cursor`、`codex`、`antigravity`。

```txt
/rulemason                   # 3. 在 AI 工具里运行一次：核对项目简介、确认红线和命令表
```

![rulemason init：勾选工具、查看计划、确认后写入，并列出改动的文件和下一步](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r1-init.gif)

<!-- TODO R9: recording of /rulemason checking the project summary, red lines, and command table. -->

之后照常开发。走 OpenSpec 时，关卡由 AI 按规矩执行，不用记命令：

```txt
/openspec-propose 功能名         # 写方案（Claude Code、Cursor、OpenCode、Antigravity；Codex 是 $openspec-propose）
/openspec-apply-change 功能名   # 写代码，写完自动精简、审查、lint、测试
/openspec-archive-change 功能名 # 归档
```

`init` 只写计划里列出的文件，不提交、不推送。结尾会给出 `check` 的结论、这次改了哪些文件、还要你处理的事，以及下一步。

<!-- TODO: measure the time from install to the first apply. Do not publish a duration until measured. -->

### 我为什么做这个

我用 AI 写代码，也用它写 PRD、方案和文案。项目功能越多，重复逻辑和死代码也越多，连工程师都很难看懂。我做这套规则，是想让 AI 写的代码更精简，逻辑更容易理解，也方便调试。

## 用和不用，差在哪

| | 不用 rulemason | 用 rulemason |
|---|---|---|
| 代码越写越多 | 重复、死代码、多余抽象慢慢堆积 | 每次写完先精简这次的改动，再交给独立审查者 |
| 规矩放在哪 | `CLAUDE.md`、`AGENTS.md` 各写一份，手动同步 | 只在一处维护；每个工具读同一份只读副本，随项目提交 |
| AI 说“写完了” | 你自己跑 lint、跑测试、逐行审 | 写完文件由 Hook 快检；收尾时 ruff、测试、前端 lint 自动跑完，必须修的问题修好再审一遍 |
| 写代码之前 | 方案好不好全靠你看 | 开启判断后，方案写完、写代码前各查一次，碰到红线就停下等你 |
| 规矩被改了 | 没人发现 | `rulemason check` 以非 0 退出，放进 CI 就能拦住 |
| 老项目接入 | lint 一片红，无从下手 | 先建基线，之后只修每次改动新引入的问题 |
| 换工具或账号 | 规矩重写一遍 | `rulemason init` 加上新工具，规矩和关卡原样带过去 |
| 密钥与线上操作 | 看 AI 自觉 | 读可以直接做；改东西每次都要你同意；删除只给入口，由人操作；密钥不进对话 |

<!-- TODO R10: recording of adding a second tool with rulemason init. The rule copies should stay the same. -->

## 怎么工作

四段防线，该软的地方保持轻量，该硬的地方去掉人工记忆依赖：

```mermaid
flowchart TB
  subgraph s0["内置规则（不膨胀上下文）"]
    direction LR
    R1["常驻 5 份规则<br/>九条写法 · 外部操作与密钥<br/>Python / React 落法 · 界面文案三档 · 编码审慎 · 检查点"]
    R2["按节点精准指路<br/>方案写法 · 产品产物审慎<br/>文案卫生（5 原则 + 3 对照）· 中文排版"]
    R1 ~~~ R2
  end
  subgraph s1["1. 写前：方案与判断"]
    direction LR
    A["/openspec-propose<br/>写方案"] --> B{"judge 审方案<br/>有 key 才用 Jev"}
    B -- 格式问题 --> A
    B -- 碰到红线 --> U["停下问你"]
    B -- 通过 --> C["/openspec-apply-change<br/>写代码前再查一次"]
    B -- 无 key --> N["格式在本机，其余待人工<br/>--lint-only 只查格式"]
  end
  subgraph s2["2. 写中：工具 Hook 快检（有问题当场喂回 AI）"]
    direction LR
    H1[".py → ruff"] ~~~ H2[".ts / .tsx → eslint"] ~~~ H3[".md → cjk + prose（hint）"] --> H4["不跑全量测试 / 不联网"]
  end
  subgraph s3["3. 收尾：检查点与审查（聚焦逻辑与边界）"]
    direction LR
    E["自动精简"] --> F["独立审查<br/>最多两轮"] --> G["ruff / 前端 lint<br/>全量测试"] --> H["界面文案 judge<br/>有 key 才用 Jev"] --> I["verification.md<br/>归档"]
  end
  subgraph s4["4. 提交 / PR：Git / CI 兜底（绕不过的终防线）"]
    direction LR
    D1["rulemason check"] ~~~ D2["ruff / eslint"] ~~~ D3["pytest"] ~~~ D4["result-check"] --> D5["分支保护"]
  end
  s0 --> s1 --> s2 --> s3 --> s4
```

| 阶段 | 做什么 | 为什么这样分 |
|---|---|---|
| **1. 写前（规则与方案）** | 常驻 5 份规则（九条写法、语言落法、编码审慎、检查点、外部操作与密钥）+ 按节点指路按需规则 + `judge` 审方案（格式在本机查，有 key 才用 Jev） | 不把长文档塞进每次纯写码会话，不膨胀上下文 |
| **2. 写中（工具 Hook 快检）** | 5 工具写后 Hook 统一调用 `rulemason hook`：`.py → ruff`、`.ts/.tsx → eslint`、`.md → cjk_typography + prose_hygiene（hint）` | 只跑快、准、低误报的检查，有问题当场喂回 AI 修 |
| **3. 收尾（检查点与审查）** | 自动精简 + 独立代码审查（最多两轮）+ 全量测试 + 界面文案检查 + `verification.md` + 归档 | 低级错已在写中消掉，审查聚焦逻辑、安全与边界 |
| **4. 提交 / PR（Git / CI 兜底）** | `rulemason check` + `ruff / eslint` + `pytest` + `result-check` + 分支保护 | Hook 是个人体验层，CI 是不挑工具、绕不过的终防线 |

<!-- TODO R3: recording of /openspec-apply-change running simplify, review, ruff, and tests, plus verification.md. -->

- **自动精简**：只动这次改动里的重复、死代码、多余抽象和过于复杂的逻辑，需求、对外行为和接口保持不变。Claude Code 里这一步用它自带的 `/simplify`。
- **独立审查**：审查者拿不到文件和命令，只看交给它的改动和方案，从需求符合、正确性、安全、代码质量、测试、改动是否干净六个方面逐项给出结论。必须修的问题，以及改动范围内能安全修的意见，会自动修好再审，最多两轮。两轮后还有必须修的，就停下来说明。不把逐条审代码交给你。
- **lint 与测试**：只修这次改动新引入的问题；改动前就有的问题列出数量，不顺手乱改。
- **判断**：方案写完、写代码前各查一次，可选。有 key 才把方案交给 Jev。设计文档的格式（否决理由、风险对策、回滚）始终在本机检查，不调用 Jev；`--lint-only` 只做这一段。没有 key 时不调用 Jev，其余规则记为待人工。
- **文案检查**：改了界面文案、并且已经开启判断时才跑。禁词和短标签在本机查；较长的文案有 key 才交给 Jev。没开判断就跳过，汇报里写明“判断层未装”。没有 key 时不调用 Jev。
- **不走 OpenSpec 的小改动**：项目有 `openspec/` 时，AI 先读已写好的规格。会破坏已承诺的行为就先停下问你；不会就直接改，改完跑 ruff 和测试。没有 OpenSpec 时不跑方案判断，直接改完同样只跑 ruff 和测试。这两种情况都不做自动精简和独立审查，也不写 `verification.md`。

## 接入后多出哪些文件

全部随项目提交，同事、云端 agent 和 CI 不装 rulemason 也能读到：

| 文件 | 作用 |
|---|---|
| `.rulemason/rules/` | 规矩正文的只读副本，只放项目用得上的（Go 项目不会收到 Python、React 的规矩） |
| `.rulemason/lint/` | ruff、ESLint 的基础规则，你项目里的配置继承它们 |
| `.rulemason/result-check/` | 文案和文档检查的预设（只在第一次写入，不覆盖你改过的） |
| 写后 Hook 配置 | 按所选工具合并写入，调用 `rulemason hook --stdin` 或 `--file`（见下表） |
| `AGENTS.md` | 项目简介、红线、命令表，以及指向规矩的标记块 |
| `CLAUDE.md` | 选了 Claude Code 时生成 |
| `.claude/skills/rulemason/`、`.agents/skills/rulemason/` | `/rulemason` 这个 skill。Cursor、Codex、OpenCode、Antigravity 共用 `.agents/` 那一份 |
| `opencode.jsonc` | 选了 OpenCode、而且项目里还没有 OpenCode 配置时生成；已有配置就只补上缺的引用 |
| `ruff.toml` 等 lint 配置 | 新建，或在你已有的配置里补上继承 |
| `openspec/config.yaml`、`openspec/specs/workflow-gates/spec.md` | 有 OpenSpec 时补上方案写法规则和关卡说明 |
| `.rulemason.yaml` | 记录选了哪些工具、rulemason 版本、接入日期，以及每个副本的校验值 |

`AGENTS.md`、`CLAUDE.md` 里，只有 `<!-- rulemason:… -->` 和 `<!-- /rulemason:… -->` 之间的内容归 rulemason 管。块外是你自己的内容，它不碰。

## 支持的工具

| 工具 | 读规矩的入口 | `/rulemason` skill | 写后 Hook | OpenSpec 命令 |
|---|---|---|---|---|
| Claude Code | `CLAUDE.md`（引用 `AGENTS.md` 和规矩副本） | `.claude/skills/rulemason/` | `.claude/settings.json` | `/openspec-propose`、`/openspec-apply-change`、`/openspec-archive-change` |
| Cursor | `AGENTS.md` | `.agents/skills/rulemason/` | `.cursor/hooks.json` | `/openspec-propose`、`/openspec-apply-change`、`/openspec-archive-change` |
| Codex | `AGENTS.md` | `.agents/skills/rulemason/` | `.codex/hooks.json`（首次须在 `/hooks` 信任） | `$openspec-propose`、`$openspec-apply-change`、`$openspec-archive-change` |
| OpenCode | `opencode.jsonc` 的 `instructions` | `.agents/skills/rulemason/`（不在 `/` 列表里时，对它说“用 rulemason skill”） | `.opencode/plugins/rulemason-hook.ts` | `/openspec-propose`、`/openspec-apply-change`、`/openspec-archive-change` |
| Antigravity | `AGENTS.md` | `.agents/skills/rulemason/` | `.agents/hooks.json` | `/openspec-propose`、`/openspec-apply-change`、`/openspec-archive-change` |

OpenSpec 的命令由 `openspec init` 生成，不同版本的文件名以它写出的为准。OpenSpec 2.0 里，Claude Code、Cursor、OpenCode、Antigravity 用技能名，例如 `/openspec-propose`；Codex 用 `$` 加上技能名。本仓库的技能在 `.agents/skills/`，Claude Code 的 `.claude/skills/` 链到同一份。

## 让你放心的设计

- **先看清楚再写**：`init` 和 `remove` 先列出要改哪些文件，你确认后才写。`update` 会直接刷新它自己管的副本和入口；你的文件（ruff、ESLint、`openspec/config.yaml` 等）缺了配置时，先列出补齐计划，确认后才写。`init`、`remove` 加 `--plan`，`update` 加 `--dry-run`，只看计划，什么都不写。
- **不替你提交，不替你推送**：写完的改动留在工作区，由你检查后提交。
- **你的配置它不硬改**：ruff 配置里写了 `select`、继承了项目外的配置、ESLint 写法认不出来时，只报告文件、行号、原文和改法，不硬改。
- **老项目不会一接入就炸**：运行 `/rulemason` 先建基线，等你确认才写。ruff 里排序有问题或没人用的 import 可以自动修；FastAPI、Typer 的参数默认值，以及脚本的正常输出，会在配置里声明。其余按文件记成“接入前遗留”。ESLint 按文件放开该文件违反的基础规则，超过上限的文件单独写复杂度上限。不整条关掉规则，也不提高全局复杂度上限。之后关卡只修新引入的问题。<!-- TODO R5: recording of an existing-project baseline. Do not publish problem counts until recorded. -->
- **CI 能拦**：规矩副本被改、工具入口缺失、lint 没继承基础规则时，`rulemason check` 以非 0 退出。只有记录的版本号更旧、副本内容相同时，仍以 0 退出。

![手改规矩副本后 rulemason check 退出码为 1，update 恢复后退出码为 0](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r4-check.gif)

- **密钥不经过对话**：`rulemason key` 在你自己的终端里输入，不显示，也不进命令历史，写在本机的 `~/.config/rulemason/env`（POSIX 上权限 600），不进任何仓库。环境变量 `TYPESAFE_API_KEY` 优先于这个文件。
- **随时能卸**：`rulemason remove --plan` 先看会删什么，确认后再卸；非交互环境加 `--yes`。生成的副本、skill、标记块和 `rulemason` 添加的 Hook 条目会去掉（用户自有的 Hook 原样保留；未修改的 OpenCode 插件才会删除）。你手改过、已经对不上记录的副本会留下并写在计划里。项目简介、红线和命令表留在 `AGENTS.md` 里。还在被引用的 ruff、ESLint 基础文件会挪到项目的 `lint/`，lint 结果不变。

![rulemason remove --plan 只列出卸载计划，工作区没有改动](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r6-remove-plan.gif)

## 怎么知道它在起作用

- AI 汇报完成时，会逐项写出精简、审查、ruff、测试各一步的结果，包括跳过了什么、为什么；走 OpenSpec 的改动还会写进 `verification.md`。
- 审查会看有没有顺手改的无关代码、注释掉的代码和调试输出。
- 同一段逻辑出现第二次就要抽成函数，没人调用的参数和函数不留下。
- `rulemason check` 第一行是“日常巡检：一切一致”。

## 一次真实整理

一个已有项目里的权限判定模块，由助手按 RuleMason 0.8.29 的规则整理。`rulemason init` 写入规则和入口，这份业务代码原样未动。当时没有可用的 AI 编码 CLI，没有做同一需求下的两组生成对照。

同一条点评者判定原来写了两遍，整理后收成一个函数，两处调用。文件开头补了一句这个模块是做什么的。

行为测试先在未改的模块上补了 4 条锁定用例，16 条通过；整理后同一组仍是 16 条通过。不连数据库的用例 101 条通过。全量是 101 条通过、145 条跳过，跳过的需要本机 Postgres，这次没有启动。`ruff check` 整理前后都是 0。`access.py` 从 120 行到 130 行，多出来的行不能当作质量变好。

下面的动图是 82 秒对照演示，不是屏幕操作实录。点开是仓库里的完整 MP4。

![整理前同一条判定写了两遍，整理后抽成一处](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-before-after.png)

[![82 秒对照演示，不是屏幕操作实录](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-contrast.gif)](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-contrast.mp4)

![核验记录：行为测试 16 到 16，不连库 101 通过，全量 101 通过、145 跳过，ruff 为 0，行数 120 到 130](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/case-access-verification.png)

## 可选：用 Jev 判断方案和文案

装好就能用的部分不需要任何账号。想让“方案有没有违反已写下的规矩”也自动把关，可以开启判断：用 TypeSafe 的 Jev 模型给方案、界面文案和直接改动的说明打出 pass / review / block。配了 key 还不等于已经启用。

1. 条件：项目在 git 里，并且已经归档了至少 3 个 OpenSpec change。`rulemason check` 的“判断”一行会写明还差什么。
2. 在自己的终端运行 `rulemason key` 配置 key（在 https://typesafe.ai/ 申请）。也可以自己设置环境变量 `TYPESAFE_API_KEY`。
3. 在 AI 工具里运行 `/rulemason`，说明要启用判断。它会整理判断规则，由你逐条确认。

没有 key 也能查格式：`rulemason judge --change 功能名 --lint-only` 只检查设计文档的格式（决策有没有写否决理由、风险有没有写对策、有没有写回滚方式），不联网。

![judge --lint-only 查出 3 条设计文档格式问题，补上否决理由、风险对策和回滚说明后通过](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r7-judge.gif)

## 常见问题

<details>
<summary><strong>和自己手写一份 AGENTS.md 或 CLAUDE.md 有什么区别？</strong></summary>

手写的规矩是一份提示词，AI 可能照做，也可能不照做；改了也没人知道。rulemason 多做了三件事：规矩在一处维护，每个工具读同一份副本；写完代码有固定的关卡；`rulemason check` 能在 CI 里发现副本被改或入口缺失。你自己的内容照样写在标记块外面。

</details>

<details>
<summary><strong>和 OpenSpec 是什么关系？</strong></summary>

OpenSpec 管“方案怎么写、怎么一步步落地”，rulemason 管“写的时候守什么规矩、写完要过哪些关”。rulemason 把方案写法规则补进 `openspec/config.yaml`，把关卡挂到 apply 和 archive 上。没有 OpenSpec 时，只接入规矩和 lint。

</details>

<details>
<summary><strong>和 superpowers、get-shit-done（GSD）这类工作流插件冲突吗？</strong></summary>

侧重点不同。它们主要管 AI 怎么规划和执行任务；rulemason 主要管代码和文档写成什么样、写完怎么检查，而且规矩随项目提交，CI 能查。

<!-- TODO: try installing rulemason together with superpowers and with GSD. Do not claim they coexist until that is done. -->

</details>

<details>
<summary><strong>会不会改坏我的项目？</strong></summary>

`init` 只写计划里列出的文件，不提交、不推送；改不了的 lint 配置只报告，不硬改。想先看看，用 `rulemason init --plan`。不想用了，用 `rulemason remove --plan` 先看会删什么。

</details>

<details>
<summary><strong>要联网吗？要付费吗？</strong></summary>

规矩、关卡、`check`、`hook`、`result-check` 和 `judge --lint-only` 都在本机运行。只有开启 Jev 判断时才会联网调用 TypeSafe，key 在 https://typesafe.ai/ 申请。收费以该网站当时的说明为准。

</details>

<details>
<summary><strong>不懂中文能用吗？</strong></summary>

命令行输出、生成的规矩和 skill 都是中文。[English](https://github.com/rulemason/rulemason/blob/main/README.en.md) 是这份说明的英文版；用的时候仍会看到中文输出。

</details>

<details>
<summary><strong>能帮我申请软著或专利吗？</strong></summary>

不能，它也不保证任何申请能通过。它能做的是让代码更精简、结构更清楚、注释到位，每次改动留有检查记录；整理申请材料时，这些都能省事。

</details>

## 常用命令

| 什么时候 | 命令 |
|---|---|
| 接入前只看计划 | `rulemason init --plan` |
| 更新前只看计划 | `rulemason update --dry-run` |
| 在 CI 读取巡检结果 | `rulemason check --json` |
| 第一次接入，或增减 AI 工具 | `rulemason init` |
| 升级之后、补齐缺的配置、恢复被改的副本 | `rulemason update` |
| 看现状和下一步，也给 CI 用 | `rulemason check` |
| 在 AI 工具里补项目简介、红线、命令表，或开启判断 | `/rulemason` |
| 诊断整个仓库的历史遗留，或按模块清理 | `/rulemason cleanup` |
| 开启判断时配一次 key | `rulemason key` |
| 手动判断一个方案 | `rulemason judge --change 功能名` |
| 单文件写后快检（供工具 Hook 或 Git Hook 调用） | `rulemason hook --file <文件>` |
| 检查一段文字、Markdown 文件或结构化输出 | `rulemason result-check --file <文档.md> --preset hint` |
| 对照归档前后的主规格问题（可选） | `rulemason archive-check --help` |
| 不用了，从项目卸载 | `rulemason remove` |

## 进阶

<details>
<summary><strong>对照归档前后的严格校验</strong></summary>

在同一个隔离项目根目录先留基线，再在样例变更后单独比较。两个命令分别调用本机 OpenSpec 的主规格严格校验，不执行归档或巡检。已用 OpenSpec 2.0.0 验证，需要含项目根和汇总信息的 JSON 1.0 报告。

```sh
# 先选项目外的私有临时目录，使用尚不存在的文件
rulemason archive-check --save "$OUT/before.json"

# 同一副本完成独立试验后，再运行下面这条命令
rulemason archive-check --compare "$OUT/before.json"
```

遇到 OpenSpec 2.0.0 的正文超长警告，命令用本机 `openspec show` 读取解析结果。按同一规格内唯一的要求名对照，插入其他要求不影响匹配。正文未变记「已有」，变长记「恶化」，缩短但仍超标记「改善，仍超标」。括号内是改前和改后的 UTF-16 长度。同名重复、等长改写或定位证据不足时记「无法确认」。改名可能同时出现「新增」和「已消失」。

其他诊断和第一版基线仍按规格、位置、级别、消息和次数对照。相同问题在文件未变时记「已有」，文件改动时记「无法确认」。新版基线为超长项额外记录名称摘要、正文摘要、长度和名称是否唯一。基线含诊断文本，仅使用本人可信的本地记录，不要提交。

退出 0 表示当前严格校验通过。退出 1 表示严格校验失败，即使只有旧问题也要停，保存模式仍会留下有效基线。退出 2 表示输入、工具或覆盖范围不可靠，不能据此判断。正式归档仍按原检查点执行，失败后不能借诊断继续巡检。

</details>

<details>
<summary><strong>放进 CI</strong></summary>

巡检分别核对已配置的 PR、分支推送和发布流程，读取执行步骤、工作目录及仓库内的组合动作。步骤名称、单纯回显和禁用步骤不算已配置，动态条件或无法解析的脚本需要人工核实。静态检查不执行工作流，实际是否通过要看当次 CI 记录。提示不改变退出码。

测试按命令入口和测试范围核对。只收集用例或查询版本不算执行，局部筛选不能证明全量覆盖。`python -m pytest`、`uv run pytest -rs` 和既有的 `make test` 别名仍可识别。

Ruff 只列文件、展示配置或打印帮助，以及 `rulemason check --help`，均不算执行检查。额外筛选规则、排除路径或更换配置需要核实。输出格式和 `rulemason check --json` 不改变检查范围。

巡检优先读取命令表标题下的表格，兼容独立旧表。围栏示例和 HTML 注释不参与判断。同名行冲突时保留能确定的命令，并提示核对。

“CI 测试环境”会定位影响 pytest 的 `PYTEST_ADDOPTS`，只显示位置和原因。工作流、任务、步骤中的设置依次覆盖，显式空字符串取消继承。只收集不算执行，筛选、动态值和非空行内赋值需核实。

检查命令出现在管道上游时，巡检按工作流、任务和步骤的 shell 设置以及直接的 pipefail 开关提示风险。动态设置需核实。失败后直接用 echo 或 printf 打印消息也会提示，不显示参数。

同一事件按目标分支或标签核对。不同分支不能互补，复杂过滤条件需要人工确认。“CI 失败处理”单列允许失败的任务或步骤、`|| true` 和 Ruff 的 `--exit-zero` 等线索。请对照实际工作流和分支保护设置复核。

把项目的 lint、测试和 `rulemason check` 一起放进 GitHub Actions，并把该 job 设为合并前必须通过。`rulemason` 版本直接从项目 `.rulemason.yaml` 的 `rulemason:` 那一行读取，运行 `rulemason update` 升级后不必再手改工作流，也不会因为谁本机升级了而失败。只有版本号更旧、副本内容相同时，照常以 0 退出。

```yaml
- uses: astral-sh/setup-uv@v7
- run: uv run ruff check .
- run: uv run pytest
- run: uv tool install "rulemason==$(sed -n 's/^rulemason: *//p' .rulemason.yaml)"
- run: rulemason check
```

![手改规矩副本后 rulemason check 退出码为 1，update 恢复后退出码为 0](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r4-check.gif)

<!-- TODO R4-ci: screenshot of a pull request whose rulemason check is red after a rule copy is edited. -->

</details>

<details>
<summary><strong>升级</strong></summary>

```bash
uv tool upgrade rulemason   # 升级本机的 rulemason：每台机器一次
rulemason update            # 刷新项目里的副本和入口：每个项目一次，改动随项目提交
```

只需一个人运行 `rulemason update` 并提交，其他人拉取后只升级本机即可。它自己管的副本和入口会直接刷新。你自己的文件（ruff、ESLint、`openspec/config.yaml` 等）缺了配置时，先列出补齐计划，确认后才写；非交互环境加 `--yes`。

</details>

<details>
<summary><strong>老项目：建基线与清理遗留</strong></summary>

接入后在 AI 工具里运行 `/rulemason`，等你确认才写。ruff 里排序有问题或没人用的 import 可以自动修；FastAPI、Typer 的参数默认值，以及脚本的正常输出，会在配置里声明。其余按文件记成“接入前遗留”。ESLint 按文件放开该文件违反的基础规则，超过上限的文件单独写复杂度上限。不整条关规则，也不提高全局上限。之后关卡只修新问题。

要清这些遗留，运行 `/rulemason cleanup`。不带模块名时只诊断、不改文件。收尾列出还没做完的模块，最后一行给出下一步：下一条清理命令，或要先提交的路径。带模块名时只清这个模块，先列计划，等你确认，也可以只同意其中几条。清完由你提交，提交说明写成 `refactor(cleanup): <模块>`，下次诊断才会把它当作已完成。

分步清理时，在首次快照前登记总步数 `steps`。中间步骤可用 `stepRequired` 指定必需项，例如 `{"1":["scenario:empty"]}`。省略的中间步骤默认核对全部必需项。当前步只采信本步的验证记录，预登记的后续文件可以暂缺。最终验收仍按 `finalRequired` 核对。

先看 `reviews` 的路径、原因和 blocking。为真时会影响当前推荐，其他待核实项仍须在收尾前复查。已知仓库元数据、许可证和常用锁文件归到 metadata。links 只列路径，不读取目标。未知可执行入口列在 executables，支持的可执行源码仍按语言检查。未知语言和有歧义的模板保留待审。

人工核对确属非生产用途后，逐个追加 `--non-production 文件` 并重新运行。只接受本次扫描内的具体路径，不能用来排除支持的普通源码。文件缺失或工作区模式与索引不一致时先复核。confirmed 记录本次确认，不保存选择。收尾时重传相同参数。生产标记优先于确认和测试标记。查重 comparison.json 两侧可填 tests、production 路径数组，快照与比较沿用生产优先规则。

要核对顺序，在可信仓库根运行 `node "<技能目录>/cleanup-report.mjs" queue [模块…]`。省略模块时按顶层目录或文件分组，显式路径用不重叠的仓库相对路径。用 `--tests 路径` 或 `--production 路径` 校正测试分类，点名测试时加 `--include-tests`。只对抽样为低的模块传 `--low 模块`。收尾用 `--after 路径` 临时排除刚做完的范围，忽略低潜力标签。路径选项可重复。

显式生产范围优先于测试范围。按 `testData`、`resources`、`configuration` 和 `unsupported` 核对测试数据、文档资源、配置模板和未知文件。混入未支持的生产语言时先复核，配置模板和无后缀文件在收尾前核实。HTML 无脚本或只有明确的外链时列入 `noInline`，不读取外链。简单的内联脚本可用 `--frontend` 单独测量，复杂标签或解析失败保留缺口。

脚本只读 Git 与工作区，用本机 Ruff 检查 Python，软指标按项目豁免统计 ARG、ERA、BLE、S110、T201。仅在可信环境加 `--frontend` 加载本地 ESLint 测量 JS 和 TS 系列。`softGaps` 单列软指标缺口。其他条件相同时，缺行数的模块排在有行数的模块之后。核对 `gaps`、`uncertain` 和实际生产清单，其他文件类型、查重和抽样需另查。未测显示 `null`，部分测到超标时 `lowerBound` 为真。单独传 `.` 等同省略模块。`coverage` 按范围列出扫描数、生成副本数、支持及未支持的文件数。队列的 `next.code` 为 `review` 时，按路径和原因核对范围、历史或缺测项，再重新诊断。按 `cleanup` 进入计划，按 `commit` 先检查待提交路径，按 `none` 结束本轮。脚本不会安装工具、提交或保存队列。

清理队列和增量审查中，每次 Ruff 调用限时 10 秒。超时会终止进程并标明未测。仅软指标超时时，仍保留已测的复杂度。

**核对复杂度测量范围**

在仓库根运行 `node "<技能目录>/cleanup-report.mjs" stats <基线> <路径…> --complexity <仓库外证据目录>`。每种工具单独建目录，保存 `complexity.json` 和两侧零阈值原始输出 `before.json`、`after.json`。目录格式如下，示例为两侧各测一个文件。

```json
{
  "schema": 1,
  "before": {"tool":"eslint","population":"production","version":"10.17.0","probeMax":0,"limit":15,"root":"/old","files":["lib/a.js"],"exit":1,"sha256":"<SHA-256>"},
  "after": {"tool":"eslint","population":"production","version":"10.17.0","probeMax":0,"limit":15,"root":"/new","files":["lib/a.js"],"exit":0,"sha256":"<SHA-256>"}
}
```

填写实际绝对根目录、版本、退出码、预期仓库相对路径及原始字节的 SHA-256 小写十六进制摘要。ESLint 逐文件取 filePath。Ruff 用 `tool=ruff`、`limit=10`，另将两侧各自清单的 `ruff check --isolated --show-files -- <文件…>` 原样存为 before.txt 和 after.txt，各自填写 showSha256。先检查标准错误。无对象时不启动工具，存空数组和空清单，Ruff 另存空文本，exit 填 0。

生产清理在 complexity.json 两侧写 `"population":"production"`。与队列使用相同的 tests、production 路径数组，显式生产优先，排除生成副本。要同时测测试文件则写 `"population":"with-tests"`，分别查看每侧 groups.production 和 groups.tests 的 files、over。没有对象的组其 over 为 null。两侧使用相同分类，不因已排队或已完成而省略范围内目标。

省略 population 或写 all 表示按语言全量取数，不接受额外分类标记。每侧 over 仅描述该侧总量。引用生产读数须核对 productionUsable，并只引用生产组。

文件清单变化时先核实两侧快照。按 comparison 中的 common、renamed 核对同路径和纯改名，用 paired 对比各组超限数。纯改名要求组内对应的内容在两侧范围内唯一，模式、分组和函数读数一致。added 和 removed 分列新增和移除的文件及超限数，不能直接用两侧总量相减。一侧为空时仍列出另一侧增删，不计算改善。范围外同时有同语言增删时，可能的改名保留待核对。出现 review 时按路径核对迁移、同内容候选或工具设置，暂不引用改善。查重仍要求生产清单相同才计算差值。

按 measurement 查看两侧。只有 measured 可比较，not_applicable 表示无对象，failed 表示工具失败，unverified 表示证据不足或口径不符。核对 gaps，未测不填零。旧的六个参数仍可回读，不能证明覆盖范围。

**确认指标属于本轮代码**

每次取数后立即在取数的工作区执行下列命令，保存标准输出。两类指标各用独立的仓库外目录。先保存对应侧原始文件和记录，再生成该侧快照。不要用现有代码补录历史快照。

```sh
node "$skill/cleanup-report.mjs" metric-snapshot "$base" before complexity "$dir" src > "$dir/before.snapshot.json"
node "$skill/cleanup-report.mjs" metric-snapshot "$base" after complexity "$dir" src > "$dir/after.snapshot.json"
node "$skill/cleanup-report.mjs" stats "$base" src --complexity "$dir"
```

将 skill、base、dir 分别设为技能目录、固定起点提交全号、证据目录。两条快照命令分别在改前和改后执行。查重把 complexity 换成 duplicates，复算用 `duplicates "$dir" --base "$base" src`。范围可传多个仓库相对路径，顺序保持相同。改前目标必须与基线提交相同。采集复杂度快照时 root 必须等于取数工作区的物理根目录。改后以当前提交和工作区普通文件为准，包含未跟踪且未忽略的目标。仅核对适用语言，查重另按生产范围筛选。

只在 usable 为真时引用本次改善。binding 中 matched 表示相符，unbound 表示无绑定或不可比，stale 表示失效。根据 changed 与 reasons 在受影响范围重新取数。历史表格及 delta 可离线查看。快照核对文件内容、模式和记录，不能证明执行过程或防止协同篡改。

**分两次采集隔离 Ruff 证据（可选）**

在仓库根使用可信原生 Ruff 的绝对路径和完整基线提交号。先建独立的仓库外目录 outside。改前运行第一行，将返回的 directory 设为 beforeDir。完成修改后运行第二行，将返回的 directory 设为 pairDir，第三行核验。

```sh
node "$skill/cleanup-report.mjs" capture-ruff --verify-ruff "$ruffBin" "$base" before "$outside" src
node "$skill/cleanup-report.mjs" capture-ruff --verify-ruff "$ruffBin" "$base" after "$beforeDir" src
node "$skill/cleanup-report.mjs" stats --verify-ruff "$ruffBin" "$base" src --complexity "$pairDir"
```

默认只采集生产代码。两次可同加 `--with-tests`，用 `--tests <路径>` 和 `--production <路径>` 指定分类。阈值 10。空清单不运行扫描，不作为零值。每次都新建子目录，失败时忽略未完成目录，保留原始记录。每个 Ruff 子进程限 10 秒、64 MiB。采集期间请勿编辑文件或切换提交。以下手工流程仍可使用。

**跨提交复核隔离 Ruff（可选）**

只在可信环境中使用原生 Ruff 可执行文件。将 ruffBin 设为它的绝对路径。两侧均用同一个版本，按各侧 files 顺序显式传入所有目标。分别保存以下两条命令的标准输出，检查标准错误、退出码和摘要。

```sh
"$ruffBin" check --isolated --no-cache --show-files -- src/a.py
"$ruffBin" check --isolated --no-cache --ignore-noqa --select C901 --config lint.mccabe.max-complexity=0 --output-format json -- src/a.py
```

在上面的两条 metric-snapshot 和一条 stats 命令中，紧接子命令插入 `--verify-ruff "$ruffBin"`，再接固定的 "$base"。采集时会重跑版本和两条隔离命令，每次限时 10 秒。采集期间不要编辑目标。隔离参数不读取项目的 Ruff 配置。复核只读程序摘要、快照、原始输出及当前目标，不执行证据中的命令。

改前必须在基线提交采集。改后采集提交须位于基线至当前提交的历史中。复核成功时 binding.revalidated 显示原提交和当前提交，仍须核对 usable。根据 differences 区分新增、删除、内容和模式变化。工具或参数不符、旧证据、查重和前端遇到提交变化时须重测。复用读数不代表暂存或拟稿检查通过。

**核对删除候选的引用**

在仓库根运行 `node "$skill/cleanup-report.mjs" references src/util.py helper`。文件相对仓库根，名称限英文字母、数字和下划线，不能以数字开头。可重复传入 `--tests checks`、`--production tests/service` 指定路径，生产优先。保存 head 与 args，换提交后重新检索。

hits 按行列出同文件和外部生产调用线索（sameFile、external）、测试引用（tests）、声明（declarations）及待核实位置（review）。先查 retain 指向的生产调用。review 仍须保留核实。逐项确认实参求值、异常和模块外影响，再记入清理计划。只有用户确认才能删除。

先看 entryPoints，核对根目录 pyproject.toml 中指向候选的脚本入口。localNames 列出其他 Python 模块有本地同名定义的调用，不计入 external。两项均为文本线索。脚本中的简单独立调用也可能列入 sameFile。

仅查该提交的 Git 文本。行内同名、注释与字符串可能误报，跨行、别名、动态注册、裸方法、二进制及未提交改动可能漏报。另查公开契约、配置、外部依赖与刻意保留项。

**预览清理交付**

按技能的拟稿步骤在仓库外准备计划、运行记录、快照和 final/draft.json，将目录设为 evidence。第一行不要求指标。第二行用原始复杂度证据核对暂存内容，省略 `--index` 则核对工作区。隔离 Ruff 复核才需要 `--verify-ruff`。

```sh
node "$skill/cleanup-report.mjs" delivery src "$evidence"
node "$skill/cleanup-report.mjs" delivery --verify-ruff "$ruffBin" src "$evidence" --complexity "$pairDir" --index
```

查看 outsideImpact 的 changed（清单内有改动）、planned（已列但无改动）、unconfirmed（未确认，阻断交付）。sources 可同时包含 committed（起点到 HEAD）、staged（HEAD 到暂存区）、unstaged（暂存区到工作区）和 untracked（未跟踪）。各项是端点差异，不能相加当作文件总数。交付目标仍以 target 为准。

在 baseline/plan.json 中可按路径补充说明，例如 `"outsideNotes":{"lib/query.py":{"module":"lib","reason":"调整调用","preserve":"保留查库顺序和异常","pending":"核实重试"}}`。未记录的说明为 null。只有经确认写入 outside 的路径才在清单内，另行核实说明和实际行为。

只在 ready 为真时交付。metrics.summary 列出配对文件的超限数，basis 给出工具、阈值与分类。生产和测试分开，缺组不当成 0。新增、移除和纯改名见 metrics.changes。请求了失效指标、目标不符或最终验证失败时，查看 gaps、binding.rerun 与 metrics.retest。默认只读。项目要求 commitlint 时，仅在信任本地工具和项目配置后，才给上述命令加 `--commitlint`。它会执行本地程序并传入完整拟稿。缺少工具、未运行或检查失败均不放行，不自动安装或提交。已跟踪文件使用外部 Git 过滤器时，预览会在比较差异前停止。

**复算查重结果**

在仓库根运行 `node "<技能目录>/cleanup-report.mjs" duplicates <仓库外证据目录>`。脚本离线只读，不运行查重工具。先按 cleanup.md 逐侧留存 jscpd 的 jscpd-report.json 或 Pylint 的 JSON 标准输出，分别原样命名为 `before.json` 和 `after.json`。查重输出可能包含源码，不要提交。另存 `comparison.json`，例如下面只有改前实测的记录。

```json
{
  "schema": 1,
  "before": {
    "status": "measured", "tool": "jscpd", "version": "5.4.2",
    "params": {"minLines": 5, "minTokens": 50},
    "files": ["src/a.py", "src/b.py"], "tests": ["tests"],
    "context": "default", "complete": true, "exit": 0, "sha256": "<SHA-256>"
  },
  "after": {"status": "not_run", "reason": "offline"},
  "manual": []
}
```

把 SHA 占位符换成对应原始文件的 SHA-256 小写十六进制值。改后实测时按同样格式填写 after。files 是实际传入的非空生产清单，使用仓库相对路径。tests 可另列测试目录。仅在确认覆盖完整、无工具错误时填 complete 为 true。context 记录影响检测的配置标识，两次保持同一口径。未运行或失败填 not_run 或 failed 和原因。

jscpd 5.4.2 成功退出码为 0，按重复对和逐对行数之和统计，重叠行可能重复计数。Pylint 4.1.3 使用 `"tool":"pylint","version":"4.1.3","params":{"minSimilarityLines":5}`，仅传 Python 文件，使用 `--output-format=json`，仅有 R0801 时退出码为 8，无命中为 0。只统计重复组。

实测为 measured，无法核实为 incomplete。仅两侧实测可比时 delta 为改后减改前，否则为 null。读取成功仍需核对每侧状态和原因。工具结果仅为检测下限，manual 单列人工发现。摘要绑定原始字节，无法证明工具实际执行、原始清单完整或配置声明真实。

<!-- TODO R5: recording of an existing-project baseline. Do not publish problem counts until recorded. -->

</details>

<details>
<summary><strong>检查中文排版和套话（result-check）</strong></summary>

`rulemason result-check` 在本机检查一份文本/Markdown 文件（`--file <文档.md>`）或已生成的结构化记录（`--record <记录.json>`），结果是确定的，不调用模型：

- `--preset hint` / `--preset strict`（以及 `prose-hygiene.hint` / `prose-hygiene.strict`）：检查套话，比如结尾的 `希望对你有帮助`。默认 hint 只提示、不拦；strict 命中就以非 0 退出。
- `--preset product-artifact.hint` / `product-artifact.strict`：检查 PRD 或需求文档里有没有“非目标”“验收标准”这类小节。只查结构，不证明需求本身写得对。
- `--preset verification-walkthrough.hint` / `verification-walkthrough.strict`：检查验证走查里有没有“可观察期望”“差距与待决”这类小节。小节在，不等于已经测过。
- 自己写检查要求，用 `type: cjk_typography` 检查中文排版：中英文之间加空格、不用全角数字、不叠用标点等。

用内置预设核对脱敏后的验证记录，无需安装项目种子。以下内容保存为 `record.json`，执行 `rulemason result-check --record record.json --preset verification-evidence` 可生成 Markdown 摘要，加 `--json` 可获取逐项报告。工具只核对记录，不执行命令，不验证证据真伪。

```json
{"schema":1,"scope":"base..HEAD","required":["tests"],
 "checks":[{"id":"tests","status":"passed","evidence":"pytest 8 passed"}],
 "before":{"count":1,"failures":[{"id":"test_empty","reason":"expected 1, got 0","rerun":"passed","evidence":"pytest -k test_empty 1 passed"}]}}
```

`required` 列出必须实际通过的检查。`passed` 需要依据，`failed`、`not_run`、`not_applicable`、`no_changes` 需要 `reason`，未执行还要给出脱敏的补跑方式 `retry`。未采用测试先行时明确写 `"before":null`。采用时逐项记录首因、复跑状态（`passed`、`failed` 或 `not_run`）与依据。核验通过返回 0，缺证、失败或无实际执行返回 1，格式错误或同一清单内标识重复返回 2。

JSON 的 `outcome` 区分核验通过 `passed`、失败 `failed`、不完整 `incomplete`、纯空比较 `no_changes` 和输入无效 `invalid`。只有第一种返回 0。`counts` 单列缺依据的通过声明和缺失的必需项，不重复计算改前复跑。`retry` 汇总未执行项的补跑方式。可选项未执行仍需检查原因和补跑方式。

若要在归档巡检中复核，给上例的 `required` 和 `checks` 都加上 `review`，记录实际审查结果。把脱敏后的**原始输入**保存为变更目录里的 `verification.json`，另保留 `verification.md`。巡检要求 `tests` 和 `review` 都有通过依据。损坏记录会提示异常，不能用 `--json` 的输出替代原始输入。没有该文件时仅查文字是否写到审查和测试。巡检提示不改变退出码或下一步。

首次创建能力时，在增量规格的 `## Purpose` 下写至少 50 个字符的用途。占位说明、注释和代码示例不能代替正文。已有主规格的增量无需重复。

归档前先从项目根目录执行 `rulemason archive-check --preflight change-a change-b`，一次列全本批变更名。只读检查每个活动变更的任务与汇报，全部通过才逐项归档。退出码 1 表示有缺口，2 表示输入无效，均须停下。仅有 Markdown 时只核对审查和测试字样，不能证明执行。预检不代替归档后的严格校验。

有结构化记录时，在原始输入顶层加 `"change":"change-a"`，与所在变更目录同名。`tests` 和 `review` 均须声明为必需且有通过依据。单份可用 `rulemason result-check --record openspec/changes/change-a/verification.json --preset archive-evidence --json` 定位缺口。从项目根使用上述相对路径，记录文件及传入路径中的目录都不能是符号链接。归档后优先匹配完整目录名。仅在 `openspec/changes/archive/` 下允许去掉一层有效的日期前缀再匹配。旧归档缺少 `change` 时会提示无法确认归属，仍须提供测试和审查通过的依据，无须改写原始记录。

`init` 和 `update` 本身不会全仓扫描你的文档，也不会改变 `check` 的退出码；但会为所选工具合并安装写后 Hook，在编辑 `.md` / `.mdx` 时即时调用 `rulemason hook`（中文排版 strict、文案卫生默认 hint 不阻断）。Hook 合并会保留你原有的配置，损坏 JSON 不强写覆盖。加 `--help` 可以看完整的范围和退出码：0 是通过（可以带提示），1 是未通过或无法判断，2 是输入有误。

![result-check 标出套话收尾和中文排版问题，改完文字后通过](https://raw.githubusercontent.com/rulemason/rulemason/main/docs/assets/r8-result-check.gif)

</details>

<details>
<summary><strong>一个文件夹里放着几个项目</strong></summary>

到每个项目里分别运行 `rulemason init`，文件夹本身不接入。这个文件夹认不出语言、下面又是别的仓库时，`init` 和 `check` 会多一行提示。一次要改几个项目时，在主要改的项目里打开 AI 工具，再把相关项目挂进来；关卡按被改文件所属的项目各跑一遍。Claude Code 挂上的目录默认不读它的 `CLAUDE.md`，需要设置环境变量：

```bash
cd products/app
CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1 claude --add-dir ../api
```

</details>

<details>
<summary><strong>给 AI 和脚本用</strong></summary>

```bash
rulemason check --json                # 结构化结果，next.code 是稳定的动作代码，退出码同上
rulemason init --plan --json          # 只列接入计划：不写文件、不提问、不运行 openspec init
rulemason update --dry-run --json     # 只列升级与补齐计划，不写文件
```

`--json` 不能单独加在 `init` 或 `update` 后面：不带 `--plan` 或 `--dry-run` 时会直接报错，不会写入。`/rulemason` 读的就是 `check --json`。

项目代码也可以把判断引擎当库用：`from rulemason.judge import load_rules, verdict_or_pending`。

</details>

<details>
<summary><strong>判断的更多用法</strong></summary>

```bash
rulemason judge --change 功能名 --dry-run     # 打印将要发送的请求，不发送
rulemason judge --copy                        # 审新增或改过的界面文案（需要 openspec/judge.yaml）
rulemason judge --direct 说明.md              # 审一份不走 OpenSpec 的改动说明
rulemason judge --template judgments          # 打印开启判断用的模板
```

`--template` 还可以是 `judge` 或 `judge_cases`。通用规则 `direct-route-respects-specs` 目前只给 review，不拦截。判断默认直连 TypeSafe。直连被按地区拒绝（HTTP 451）、而且本机已经设了代理时，会改走代理并提示一句；没有代理就不会自己找一个。Linux 和 WSL 只认 `HTTPS_PROXY` 这类环境变量；macOS 和 Windows 还能读系统代理。

</details>

## 出了问题怎么办

先运行 `rulemason check`，照第一行做：

| `check` 第一行 | 原因 | 怎么办 |
|---|---|---|
| `接入：运行 rulemason update` | 副本或标记块被手改、入口缺失、配置没补齐 | 运行 `rulemason update`；要改规矩，到 rulemason 仓库改了再发新版本 |
| `接入：修改 .gitignore，放行 skills/rulemason/（副本要随项目提交）` | `.gitignore` 忽略了工具目录，副本提交不上去 | 改成只放行 `skills/rulemason/`；说明单独写一行，git 不支持行尾注释 |
| `接入：运行 rulemason init` | 这个目录还没接入 | 在要接入的目录运行 `rulemason init` |
| `接入：手动修改 <文件>（rulemason update 改不了）：…` | lint 配置有 rulemason 不替你决定的写法 | 按报告“接入 lint 继承”下写明的文件、行号和做法改，再运行 `rulemason check` |
| `接入：先修正 .rulemason.yaml` | 清单被改坏，读不出来 | 按提示修正，或删掉它后重新 `rulemason init` |
| `补项目信息：在 AI 工具中运行 /rulemason` | 项目简介、红线或命令表还待确认 | 在 AI 工具里运行 `/rulemason` |
| `日常巡检：先升级本机 rulemason` | 项目记录的版本比本机安装的新 | 先 `uv tool upgrade rulemason`，或按记录的版本安装 |
| `日常巡检：一切一致；版本号落后（…），副本内容相同` | 只是记录的版本比本机旧，副本内容相同 | 可以照常使用；要更新记录再运行 `rulemason update`。退出码仍是 0 |

## 参与修改

改共享规矩会影响所有接入的项目：在本仓库开 OpenSpec change，在受影响的项目里验证，发布新版本后各项目运行 `rulemason update`。

```bash
git config core.hooksPath .githooks   # 启用提交前钩子，拦截本机绝对路径（每个 clone 一次）
uv sync
uv run ruff check .
uv run pytest
```

## 许可证

[Apache-2.0](https://github.com/rulemason/rulemason/blob/main/LICENSE)。版权声明见 [NOTICE](https://github.com/rulemason/rulemason/blob/main/NOTICE)。
