# Tasks

## 1. 先写会失败的断言

- [x] 1.1 在 `tests/test_templates.py` 新建 `test_cleanup_branch_triage_wording`，按段落截取断言：代理指令段（第 3 步）含「拆函数之前先给分支归类」、提前返回、映射表或派生表、「同一判断出现在多处的合并」、「三类都不是才拆」、「保留 `if` 是正常结果」、「不为减少分支引入只有一个实现的策略或多态」、「要改数据形状才能消掉的分支」与「建议另起 change」；「逐函数复杂度报告」一段含「分支合计只用来观察」「不当作要达到的目标」与嵌套函数移到外层的提醒。验证：`uv run pytest tests/test_templates.py -k branch_triage` 失败，失败的正是这些新断言
- [x] 1.2 在 `tests/test_complexity_report.py` 新增用例：改前一个复杂度 21 的函数，改后为复杂度 3、8、7、6 的四个函数，表头含「分支合计」，汇总行两侧分支合计都是 20。验证：`uv run pytest tests/test_complexity_report.py` 中新用例失败

## 2. 改实现

- [x] 2.1 改 `skills/rulemason/complexity-report.mjs`：`summary` 加一项「分支合计」（各函数复杂度减 1 后相加），表头与对齐行各加一列。验证：1.2 的新用例通过
- [x] 2.2 把 `test_eslint_suppressed_and_anonymous_at_threshold` 的两行汇总行断言改成带新列的等价断言（前三列原值不变，只在行末补分支合计：改前 0，改后 42）。验证：该测试通过；改前改后写进 `verification.md`
- [x] 2.3 改 `cleanup.md` 第 53 行代理指令，在「不刚好卡在上限；」之后接一个分句：拆函数前先归类（提前返回 / 映射表或派生表，React 照 react.md「重构等价性」对映射表键的限制 / 合并重复判断），三类都不是才拆，保留 `if` 是正常结果，不为减少分支引入只有一个实现的策略或多态；要改数据形状才能消掉的分支不改，写进汇报「建议另起 change」并附文件、行号与建议的改法。验证：1.1 中代理指令段的断言通过
- [x] 2.4 改 `cleanup.md` 第 45 行复算一条：写明分支合计只观察、不作目标，Python 嵌套函数移到外层造成的下降不算消掉分支。验证：1.1 中对应断言通过；`uv run pytest tests/test_templates.py` 通过，全文不超过 70 行

## 3. 整体核对

- [x] 3.1 运行 `uv run ruff check .` 与 `uv run pytest`。验证：两条命令都通过；因改写而改的既有原文断言逐条列出改前改后，没有删除或放宽
- [x] 3.2 对照规格增量的每个 Scenario，在改后的 `cleanup.md` 与 `complexity-report.mjs`（或其测试）里找到对应处。验证：在 `verification.md` 列出「Scenario → 文件与行号」，没有找不到的
- [x] 3.3 拿接入项目一次已有清理的两侧 lint JSON 只读复算新报告，看原三列是否不变、分支合计是否基本持平；本机拿不到这份证据时写明原因并跳过。验证：`verification.md` 写明所用提交号与两侧合计，或跳过的原因；不改动、不提交接入项目

## Workflow follow-up

- 归档本 change，规格并入主 specs。
- 发版：最后一位加一。
- 按本机项目指令写阶段学习文档。
