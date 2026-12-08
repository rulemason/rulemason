# 验证报告：python-parse-at-boundary

## 检查点逐项结果

| 步骤 | 结果 |
|---|---|
| apply 前判断 | `rulemason judge --change python-parse-at-boundary`：pass 3 / review 0 / block 0 |
| 自动精简 | 无代码改动，跳过精简：diff 只有一条规则正文、一处测试断言与版本号 |
| 独立审查第 1 轮 | 无 block，review 4 条，见下文 |
| 独立审查第 2 轮 | 无 block；测试一项转为 pass，剩 3 条 review 需要用户决定，见下文 |
| 用户决定后的修改 | 两处措辞按用户决定改完，重跑判断、ruff、测试与规格校验，见「用户决定后的修改」 |
| ruff | 审查的修改落地后跑 `uv run ruff check .`：All checks passed |
| 测试 | 同一状态下跑 `uv run pytest`：810 passed。常驻规则合计 10098 个字符，上限 10100 |
| 判断回归 | 命令表没有这一行，跳过。本次没改判断规则，也没改 `JEV_MODEL` |
| 前端 lint、文案检查 | 本仓库无前端、无界面文案，跳过 |
| 额外步骤 | 改了 `rules/python.md`。这一条没有对应的机械检查，接入项目的 ruff 与测试结果不受影响；接入项目要等发版并运行 `rulemason update` 后才拿到新副本，行为验收（见 tasks 的后续事项）未做 |
| 本仓库巡检 | `rulemason check`：日常巡检：一切一致 |
| 规格校验 | `openspec validate python-parse-at-boundary --strict`：通过 |

## 先失败再通过

加断言后、加正文前，`uv run pytest tests/test_templates.py` 结果是 1 failed, 41 passed，失败在 `test_rules_wording_key_sections` 的新断言上。加正文后 42 passed。

## 改过的断言

只在既有测试 `tests/test_templates.py::test_rules_wording_key_sections` 里新增断言，没有删改已有断言。新增的这一条在审查后收紧过一次：

- 改前：`rules/python.md` 全文含「新代码要读字段的外部输入」与「在入口解析成数据类或校验模型」
- 改后：先取出以「- 新代码里要读字段的外部输入」开头的那一行，再断言这一行同时含「在入口解析成数据类或校验模型」与「内部函数不再逐层判空、判类型」

## 独立审查

审查者是只读材料的子代理，没有读仓库文件，也没有运行命令。

第 1 轮四条 review 与处理：

1. 测试断言不要求两个片段在同一行，也没覆盖后半句。已修，见上一节。
2. 规格增量写「内部函数接有类型的参数」，正文没有这半句。当时未改，待用户决定。
3. 正文「新代码要读字段的外部输入」有断句歧义，建议写成「新代码里要读字段的外部输入」。当时未改，待用户决定。
4. AGENTS.md 写「要加一句，先合并或删掉一句」，本次净增一句、没有合并或删除。未改：加句后仍在上限内，design 决策 4 写明不合并；余量只剩 2 个字符，下次加句必须先腾字数。

第 2 条与第 3 条没有自行修改的原因：正文与规格的措辞都经用户确认过，改它们等于改方案。

第 2 轮结论：第 1 条修复到位；第 2 条要在归档前决定，否则主规格会写着正文没有的半句话。审查者另提了一个可选加强：括号里的「（请求体、配置、第三方响应）」没有被断言。未采纳，现有断言已覆盖这条落法的关键内容。

## 用户决定后的修改

用户决定第 2、3 条都改：

- 规格增量删掉「内部函数接有类型的参数，」半句，与正文一致。
- 正文改为「新代码里要读字段的外部输入……」，多 1 个字符，合计 10098；proposal、design、tasks 里引用的原文与测试断言的行首同步改。

改完后重跑：`rulemason judge --change python-parse-at-boundary` pass 3 / review 0 / block 0；`uv run ruff check .` 通过；`uv run pytest` 810 passed；`openspec validate python-parse-at-boundary --strict` 通过。这两处是措辞修改，没有再开第三轮审查。

## 行数对照 design 估计

| 文件 | 估计 | 实际 |
|---|---|---|
| `rules/python.md` | +1 | +1 |
| `tests/test_templates.py` | +1 到 +2 | +2 |
| `src/rulemason/__init__.py` | 改 1 | 改 1 |

没有超出估计的文件。

## 未做的事

- 没有提交、没有推送、没有发版。
- 接入项目的行为验收未做。
- 本仓库的 Python 样板 `src/rulemason/judge/judge.py` 仍有字典参数；落法只约束新代码，本次不改。
