# Verification

## 实现与验证走查

- 新增回归测试先因缺少「文件内生产调用」失败，补齐计划与复核后通过。精简时复用主会话复核和用户确认步骤。
- 临时样例检索到只有测试导入的函数在文件内仍有生产调用。执行跨模块调用，未用参数的取值表达式先抛出 LookupError，证明须保留求值。删除页面样例后，共享键仍使用，独占键只剩两份翻译，另有动态前缀。按指引走查分别为排除、汇总提示、待核实。
- 独立审查首轮发现重排参数也可能改变异常顺序，将适用条件从删参数扩大为所有参数变更并补充测试，第二轮六项通过。

## 检查结果

- 方案和实现前分别运行 `rulemason judge --change cleanup-impact-analysis`，每次 3 项通过，无 review 或 block。`openspec validate cleanup-impact-analysis --strict` 通过。
- 接入验证使用已有接入项目的配置和技能文件建立隔离副本，运行本地源码的 `rulemason update --yes` 两次。两处技能正文逐字一致，第二次清单稳定。仅验证分发和指引，未跑真实用户全仓清理。
- `uv run ruff check .` 通过，`uv run pytest -q --tb=short` 全部通过（835 项），`git diff --check` 通过。
- 本批改动量（按相邻批次对比）为 `cleanup.md` +5/-1，`tests/test_templates.py` +12。估计分别为 10 行、20 行，未超过两倍。原有断言均保留。
- 无前端、界面文案、判断规则或模型变更，跳过前端 lint、文案检查和判断回归。共享 rules 与 lint 未变。
