# Design

## Context

- 清理已从项目 lint 取得前端文件清单，在两棵树上复用同一份 ESLint 与插件，并校验文件数及解析结果。见 `skills/rulemason/cleanup.md:31–36`。探针目前拒绝阈值 0，见 `skills/rulemason/complexity-probe.mjs:6–12`。
- 副本清单见 `src/rulemason/shared.py:46`。wheel 已按目录收录清理 skill，见 `pyproject.toml:60–64`；`tests/test_templates.py:48` 核对分发文件名。
- 当前报告只规定在清理后给出超标个数与最高值，见 `openspec/specs/rules-layer-setup/spec.md:528`。这次增加两侧明细，涉及取数、配对和副本升级。

## Goals / Non-Goals

维护者拿同一批原始输出和复算命令即可得到同一张表。汇总按语言和范围分别解释；报告只说明 lint 测到的复杂度，行为等价仍由清理流程的其他证据支持。

## Decisions

### 分开取数阈值与报告阈值

改前和改后分别用阈值 0 收集函数，生成表时再按用户本轮的目标阈值分组。前端在现有探针显式传入 `PROBE_MAX=0`；缺失、空白、负数和非整数仍报错。收集 `messages` 及 `suppressedMessages` 中的 complexity 项。Python 在两棵树分别用同版 Ruff 执行 `ruff check --isolated --ignore-noqa --select C901 --config 'lint.mccabe.max-complexity=0' --output-format json`，传入该侧范围内的文件。保留原先诊断用的正阈值。否决只保存超标告警的做法，因为旧函数一旦降到阈值以下就无法恢复它的实际值。

### 比较同一路径中可唯一识别的函数

每侧按各自仓库根将文件转换为相对路径，按工具报告的名称分组，行号仅用于定位。具名且唯一出现的记录才按路径和名称配对；匿名、重名记录逐侧列出。路径或名称变化按消失、新增处理。输出稳定排序的 Markdown 明细，并按侧对原始记录统计最高值、超标数、卡在阈值上的个数。否决按相邻行或最接近的数配对，因为拆分和移动会改变二者。

### 用清理 skill 附带的脚本离线生成报告

附带 `complexity-report.mjs`，仅用 Node 标准库，读取同一种工具的两份 JSON、各侧根路径和报告阈值。清理说明负责记录提交或工作区状态、工具版本、实测清单、未测文件和复算命令。以实测清单核对范围：ESLint 每文件均有结果；Ruff 的 JSON 只含诊断，取数时另核对 `--show-files` 与预期文件。任一侧解析失败、文件缺失、遇到无法识别的复杂度值或工具异常退出，停止该组比较并报告原因。两侧采集都有效时允许某侧没有函数。否决新增独立报告命令，因为现有调用者是清理 skill，脚本可沿用现有副本分发与校验机制。

## Risks / Trade-offs

- [没有 Node 的 Python 环境无法生成对比表] → 保留 Ruff 原始输出，汇报写明缺少 Node 与复算命令；其他可执行的清理检查照常进行。
- [工具升级改变诊断文本] → 用两种工具的真实输出验证解析；无法提取数值时显式报告失败。
- [ESLint 与 Ruff 对嵌套函数的归属不同] → 表头标明工具及版本，每种语言单独汇总，沿用工具实际归属。
- [工作区在两次取数之间改变] → 记录每侧提交及未提交改动状态，保留各侧输入与实际清单供复算。

## 文件与估计改动行数

| 文件 | 预计新增或修改行数 | 用途 |
| --- | ---: | --- |
| `skills/rulemason/complexity-report.mjs` | 160 | 校验、配对、汇总和输出 |
| `skills/rulemason/complexity-probe.mjs` | 6 | 接受显式零阈值 |
| `skills/rulemason/cleanup.md` | 14 | 两种语言取数、汇报和失败说明 |
| `src/rulemason/shared.py` | 1 | 登记报告脚本 |
| `tests/test_templates.py` | 18 | 副本清单、探针参数与旧用法 |
| `tests/test_complexity_report.py` | 135 | 原始输入到报告的回归用例 |
| `tests/test_init.py` | 20 | 从仅有探针的副本升级与回读 |

## Migration Plan

先使探针能全量取数并验证报告脚本，再一起分发脚本与清理说明。在临时项目验证首次接入、旧版升级及再次巡检后发布。已接入项目按现有方式升级工具并运行 `rulemason update`。回滚时恢复此前工具版本，用该版本更新受管理的副本，核对清单及探针；已保存的测量输入可保留。
