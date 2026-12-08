# 验证报告：python-boundary-rely-on-types

## 检查点逐项结果

| 步骤 | 结果 |
|---|---|
| apply 前判断 | `rulemason judge --change python-boundary-rely-on-types`：pass 3 / review 0 / block 0 |
| 自动精简 | 无代码改动，跳过精简：diff 只有规则正文、测试断言与版本号 |
| 独立审查第 1 轮 | 无 block，review 4 条，见下文 |
| 独立审查第 2 轮 | 无 block，review 2 条：一条可选的已修，一条待用户决定，见下文 |
| 用户决定后的修改 | 正文按用户决定加「可空字段照判」，重跑判断、ruff、测试与规格校验，见「用户决定后的修改」 |
| ruff | 两轮审查的修改都落地后跑 `uv run ruff check .`：All checks passed |
| 测试 | 同一状态下跑 `uv run pytest`：810 passed。常驻规则合计 10096 个字符，上限 10100 |
| 判断回归 | 命令表没有这一行，跳过。本次没改判断规则，也没改 `JEV_MODEL` |
| 前端 lint、文案检查 | 本仓库无前端、无界面文案，跳过 |
| 额外步骤 | 改了 `rules/python.md`。这两句没有对应的机械检查，接入项目的 ruff 与测试结果不受影响；接入项目要等发版并运行 `rulemason update` 后才拿到新副本，行为验收（见 tasks 的后续事项）未做 |
| 本仓库巡检 | `rulemason check`：日常巡检：一切一致 |
| 规格校验 | `openspec validate python-boundary-rely-on-types --strict`：通过 |

## 先失败再通过

改断言后、改正文前，`uv run pytest tests/test_templates.py` 结果是 1 failed, 41 passed，失败在入口解析一句的断言上。ruff 一句的断言排在它后面，pytest 没有执行到；单独对改前的正文求值，结果是 False。改正文后 42 passed。

## 改过的断言

都在 `tests/test_templates.py::test_rules_wording_key_sections`。

改了一条既有断言，片段换成新原文，没有放宽：

- 改前：入口解析那一行含「在入口解析成数据类或校验模型」与「内部函数不再逐层判空、判类型」
- 改后：同一行含「在入口解析成数据类或校验模型」与「内部函数靠类型，可空字段照判，不再逐层判空、判类型」

新增一条断言，两轮审查后各收紧一次：

- 最初：ruff 那一行含「继承共享的基础配置」与「`noqa`」
- 第 1 轮后：再加「注明原因」
- 第 2 轮后：「`noqa`」换成「不逐行加 `noqa`」，把否定词也钉住

## 独立审查

审查者是只读材料的子代理，没有读仓库文件，也没有运行命令。

第 1 轮四条 review 与处理：

1. ruff 一句的新断言没覆盖「注明原因」。已修。
2. 没有检索仓库其他位置是否引用 ruff 两句的旧原文。已检索：`git grep` 这两句的旧片段（排除 change 目录），只命中 `rules/python.md` 改后的那一行，没有其他引用。
3. 「靠类型」只是隐含地消除歧义，建议正文明写，例如「内部函数靠类型，可空字段照判，不再逐层判空、判类型」，多 7 个字符，合计 10096。当时未改，待用户决定：这与 design 决策 1 相悖，措辞经用户确认过，改它等于改方案。
4. 新断言的失败是单独求值得到的。如实写在上面「先失败再通过」一节。

第 2 轮：第 1、2 条处理到位；另提一条可选加强（断言没查否定词），已修；第 3 条留给用户决定是妥当的，不算 block。规格里「类型允许为空的字段仍按类型判空」可由正文的「靠类型」加九条第 8 条「类型已排除的空值」推出，正文与规格不矛盾。

## 用户决定后的修改

用户决定采纳第 1 轮第 3 条：正文改为「……内部函数靠类型，可空字段照判，不再逐层判空、判类型。」多 7 个字符，合计 10096，剩 4。测试断言的片段、proposal、design 决策 1 与 tasks 里引用的原文同步改。规格增量正文已含「类型本身允许为空的字段，内部函数 MUST 仍按类型判空」，不用改。

改完后重跑：`rulemason judge --change python-boundary-rely-on-types` pass 3 / review 0 / block 0；`uv run ruff check .` 通过；`uv run pytest` 810 passed；`openspec validate python-boundary-rely-on-types --strict` 通过。这是审查建议的措辞，没有再开第三轮审查。

## 行数对照 design 估计

| 文件 | 估计 | 实际 |
|---|---|---|
| `rules/python.md` | 改 1，删 2 加 1 | 改 1，删 2 加 1 |
| `tests/test_templates.py` | 改 1，+2 | 改 1，+2 |
| `src/rulemason/__init__.py` | 改 1 | 改 1 |

没有超出估计的文件。

## 未做的事

- 没有提交、没有推送、没有发版。
- 接入项目的行为验收未做。
