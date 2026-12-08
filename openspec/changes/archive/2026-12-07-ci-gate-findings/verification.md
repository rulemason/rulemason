# 验证报告：ci-gate-findings

## 检查点逐项结果

| 步骤 | 结果 |
|---|---|
| apply 前判断 | `rulemason judge --change ci-gate-findings`：pass 3 / review 0 / block 0。之后只改了实现与测试，没有改方案产物 |
| 自动精简 | 本会话没有 `/simplify`，按 `rules/workflow-gates.md` 手工看过。第一遍没有可安全删的重复：覆盖规则不同，新函数都有调用方。审查补测试后，两处相同的命令表改写抽成 `_confirm_ci_commands` |
| 独立审查第 1 轮 | 无 block，review 4 条，见下文 |
| 独立审查第 2 轮 | 无 block、无 review |
| ruff | 两轮审查的修改都落地后跑 `uv run ruff check .`：All checks passed |
| 测试 | 同一状态下跑 `uv run pytest`：810 passed |
| 判断回归 | 命令表没有这一行，跳过。本次没改判断规则，也没改 `JEV_MODEL` |
| 前端 lint、文案检查 | 本仓库无前端、无界面文案，跳过 |
| 额外步骤 | 没改 `rules/` 与 `lint/`，不触发 |
| 本仓库巡检 | 见下文 |

## 改过的断言

这些断言都在本次新增的测试里，只收紧，没有删、没有放宽。

`tests/test_templates.py::test_skill_and_readmes_cover_ci_gate_verification_and_fill`：

- 改前：补项目信息一节只要含「核对与补齐 CI」
- 改后：同一节还要含「读工作流原文」，并且不含 `findings`

`tests/test_update.py::test_update_hints_when_ci_gates_missing_or_pin_drifted`：

- 工作流改前含 `ruff check .`，改后只钉 `rulemason==0.4.0`，对准规格「未包含 ruff」
- dry-run：改前输出不含子串 `CI`，改后不含完整提示句 `update.CI_TIP`
- 写入后：改前只要输出里有「提示：」、`/rulemason` 和 `CI`，改后要求含完整提示句

`tests/test_update.py::test_update_stays_silent_about_ci_when_all_gates_present`：

- 改前：输出不含子串 `CI`
- 改后：输出不含完整提示句

## 行数对照 design 估计

| 文件 | 估计 | 实际 |
|---|---|---|
| `src/rulemason/check.py` | +65 | +110 / −14 |
| `src/rulemason/update.py` | +10 | +10 |
| `skills/rulemason/SKILL.md` | +20 | +9 / −2 |
| `README.md` | +12 | +4 / −2 |
| `README.en.md` | +12 | +4 / −2 |
| `tests/test_check.py` | +95 | +130 |
| `tests/test_update.py` | +25 | +66 |
| `tests/test_templates.py` | +20 | +17 |

`tests/test_update.py` 超出一倍：原用例大约 +34 行；审查又补了「只版本不一致」和「无 OpenSpec 时提示出现、最后一行仍是检查点未启用说明」，并抽出共用的 `_confirm_ci_commands`。

## 独立审查第 1 轮

审查者是只读一份材料文件的子代理。无 block。4 条 review 都已修：

- 补项目信息第 6 步原先只在粗筛 findings 非空时才进入「核对与补齐 CI」。规格要求本地检查通过后读工作流原文，指出局部命令和吞掉失败。已改成通过后就读原文，有缺项再询问写入。
- `_test_covered` 的注释写成「pytest 覆盖包装脚本」，代码却是只有一条测试命令时，出现 `pytest` 即算覆盖。注释已改成与代码、与规格括号一致。行为没改：单条 `make test` 仍可由 `pytest` 覆盖，多条并列时 `pytest` 不顶替不含 `pytest` 的命令。
- 去掉 `cd ` 前缀的原因、以及 `ci_missing_gates` 在有工作流时第二项恒为 `None`，已写进注释和 docstring。
- `update` 测试补上缺 `ruff` 的完整提示句、只版本不一致仍提示，以及无 OpenSpec 时最后一行仍是 `CHECKPOINTS_OFF`。

## 独立审查第 2 轮

无 block、无 review。第 1 轮 4 条都核对过。按检查点不审第 3 轮。修完后的 ruff 与全量测试结果见上表。

## 本仓库巡检

写本文件之前，`uv run rulemason check` 退出码为 0。「CI 缺少的检查」与「CI 钉的版本与记录不一致」都是「一致」。识别表 CI 一行为「有，未引用 rulemason」（本仓库工作流不安装 rulemason）。「最近归档的检查点记录」当时列出本 change 没有 `verification.md`。

写完本文件后再跑一次：退出码仍为 0，两项 CI 巡检仍为「一致」，该条变为「ci-gate-findings：尚未归档」。
