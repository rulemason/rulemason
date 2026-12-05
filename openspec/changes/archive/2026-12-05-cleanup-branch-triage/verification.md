# 验证报告：cleanup-branch-triage

## 检查点逐项结果

| 步骤 | 结果 |
|---|---|
| apply 前判断 | `rulemason judge --change cleanup-branch-triage`：pass 3 / review 0 / block 0 |
| 先写会失败的测试 | `test_cleanup_branch_triage_wording` 与 `test_branch_total_ignores_how_many_functions` 实现前均失败，失败处就是新句子与新表头；实现后通过 |
| 自动精简（`/simplify`，四个角度） | 效率、层次两个角度无发现。采纳 1 条：新措辞测试里照抄旧测试的同一句行尾注释，删掉。未采纳 2 条：新用例与改过的 ESLint 用例都验了合计（只有新用例验「拆分不改变合计」与表头，保留）；新措辞测试与 `test_skill_legacy_cleanup_section` 截取同一段代理指令（沿用「一条 change 一个测试」的既有做法，tasks 1.1 也要求新建） |
| 独立审查第 1 轮 | 无 block，见下文 |
| 独立审查第 2 轮 | 无 block，见下文 |
| ruff | 两轮审查修复全部完成后重跑 `uv run ruff check .`：All checks passed |
| 测试 | 两轮审查修复全部完成后重跑 `uv run pytest`：788 passed |
| 判断回归 | 命令表无此行，跳过 |
| 前端 lint、文案检查 | 本仓库无前端、无界面文案，跳过 |
| 额外步骤 | 没改 `rules/` 与 `lint/`，不触发；task 3.3 的只读复算见下文 |

## 改既有测试的断言（task 2.2）

`tests/test_complexity_report.py::test_eslint_suppressed_and_anonymous_at_threshold`，只在行末补新列，前三列原值不变：

- 改前：`"| 改前 | 无 | 0 | 0 |"` → 改后：`"| 改前 | 无 | 0 | 0 | 0 |"`（空侧）
- 改前：`"| 改后 | 16 | 1 | 1 |"` → 改后：`"| 改后 | 16 | 1 | 1 | 42 |"`（13 + 15 + 14）

旧断言是子串匹配，加列后仍会通过；补上新列是加强，不是放宽。没有删除断言。

## 规格场景对照（task 3.2）

| Scenario | 对应处 |
|---|---|
| 拆函数前先给分支归类 / 分支只是数据不同 | `skills/rulemason/cleanup.md:53`「各分支只是数据不同的改成映射表或派生表（React 照 react.md「重构等价性」对映射表键的限制）」；断言 `tests/test_templates.py:286` |
| 拆函数前先给分支归类 / 分支是业务逻辑本身 | `cleanup.md:53`「三类都不是才拆成有名字的小函数，保留 `if` 是正常结果」 |
| 拆函数前先给分支归类 / 要改数据形状才能消掉 | `cleanup.md:53`「要改数据形状才能消掉的分支……不改数据形状，写进汇报的「建议另起 change」并附文件、行号与建议的改法」 |
| 清理报告 / 原有三个场景 | 实现未动相关逻辑，原测试仍通过 |
| 清理报告 / 拆函数不改变分支合计 | `skills/rulemason/complexity-report.mjs:126`、表头第 144 行；`tests/test_complexity_report.py:61`（21 → 3+8+7+6，两侧都是 20）；「只观察、不作目标」见 `cleanup.md:45` |

## 接入项目只读复算（task 3.3）：跳过

本机的接入项目 clone 停在旧提交，没有任何 `cleanup-step` 提交（`git log --all --grep=cleanup-step` 为 0 条），也没有保存的两侧 lint JSON，拿不到证据。原三列不变这一点由既有用例覆盖（前三列的期望值未改）。接入项目未改动、未提交。

## 行数对照 design 估计

| 文件 | 估计 | 实际 |
|---|---|---|
| `skills/rulemason/cleanup.md` | 改写第 45、53 行，净增 0 行 | 改写 2 行，净增 0 行，全文 61 行 |
| `skills/rulemason/complexity-report.mjs` | ~5 | +5 / −3 |
| `tests/test_complexity_report.py` | ~14 | +14 / −2 |
| `tests/test_templates.py` | ~10 | +12 |

没有超出一倍的文件。

## 独立审查第 1 轮

审查者是只读一份材料文件的子代理。无 block，review 逐条核实后的处理：

已修：

- `complexity-report.mjs` 注释里的「拆函数本身不改变合计」对 Python 嵌套函数外移不成立 → 删掉后半句。
- `cleanup.md:53`「……的分支不改」宾语不清，可能被读成整个函数不动 → 改成「不改数据形状」。
- 新措辞测试没断言 React 映射表键的限制、附文件与行号、Python → 补了「对映射表键的限制」「不改数据形状」「并附文件与行号」「Python 的嵌套函数」。

当时未修、留给用户决定的（都要改规格或来源原文的措辞），处理结果见文末「审查后对齐措辞」：

- 规格 ADDED 正文「三类都不是的分支 SHALL 拆成有名字的小函数」读起来是必须拆，与主规格「只能靠透传大量参数才能拆开的函数放弃拆分」有张力。
- Scenario「要改数据形状才能消掉」写了「建议的状态划分」，Requirement 正文与 `cleanup.md` 只写文件与行号。
- 空侧的分支合计输出 0，规格只写了「数量为 0，最高值标为无」，没单独点名分支合计。
- 「三类都不是才拆」可能被读成「函数里只要有前三类分支就不许拆」。这是来源文档的原文，改写会变义。
- 主会话的收尾汇报是否转述代理的「建议另起 change」：要改 `SKILL.md`，design 的 Non-Goals 排除，留作后续。

不改：测试变量 `section` 装的是全文，同文件既有测试同名同用法，保持一致。

## 独立审查第 2 轮

无 block。第 1 轮 3 条已修项逐条核对属实，16 个断言串逐字出现在新增行里。新 review 1 条（可选）：`cleanup.md:45` 没写分支合计的口径 → 补「（各函数复杂度减 1 后相加）」并加一条断言。只剩 review，按检查点不审第 3 轮；修后重跑 ruff 与全量测试，结果见上表。

## 审查后对齐措辞（用户确认）

两轮审查之后，用户同意按建议处理第 1 轮留下的五条：

- 改了两条。规格 ADDED 正文改成「三类都不是的分支 SHALL 按计划的复杂度目标拆成有名字的小函数，只能靠透传大量参数才能拆开的仍放弃拆分」，`cleanup.md:53` 原本就把这两句写在一起，不用改。汇报要附的内容统一成「文件、行号与建议的改法」：规格正文与 Scenario、proposal、tasks 2.3、`cleanup.md:53` 和 `test_cleanup_branch_triage_wording` 的对应断言串（原「并附文件与行号」）一并改了。
- 三条不动：空侧分支合计输出 0；「三类都不是才拆」保留来源原文；主会话收尾汇报转述「建议另起 change」留到出现实际漏报再做。

改后重跑：`openspec validate cleanup-branch-triage --strict` 通过；`rulemason judge --change cleanup-branch-triage` pass 3 / review 0 / block 0；`uv run ruff check .` All checks passed；`uv run pytest` 788 passed。ADDED 正文 305 字符，`cleanup.md` 仍 61 行。这次改动没有再过独立审查。
