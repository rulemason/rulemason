# Verification

## 实现与验证走查

- 新增模板用例先因缺少排序字段失败，更新后通过。人工走查三个干净模块，9 个超标、未测、确认零超标且精简潜力低，依次推荐、保留、合并跳过。前五个均跳过时允许点名未抽样模块。
- 两个生产文件及一个同内容测试文件，按生产清单连续跑两次 jscpd 5.4.2，各报 1 对重复，无测试路径。隔离 Ruff 实测 2 个超标函数。
- 精简时将收尾排序改为引用诊断。独立审查首轮指出混合项目的 Pylint 范围和非零退出误判。两份重复 Python 文件实测 Pylint 4.1.3 返回 8 和 R0801，已限定输入语言并保留该结果，第二轮六项通过。
- 规格初检提示既有场景更名会导致归档遗漏，恢复原场景名并限定其适用条件后通过。

## 检查结果

- 方案和实现前分别运行 `rulemason judge --change cleanup-diagnostic-priority`，每次 3 项通过，无 review 或 block。`openspec validate cleanup-diagnostic-priority --strict` 通过。
- 接入验证使用已有接入项目的配置和技能文件建立隔离副本，运行本地源码的 `rulemason update --yes` 两次。两处技能正文逐字一致，第二次清单稳定。仅验证分发和指引，未跑真实用户全仓清理。
- `uv run ruff check .` 通过，`uv run pytest -q --tb=short` 全部通过（834 项），`git diff --check` 通过。
- 本批改动量（按相邻批次对比）为 `cleanup.md` +6/-4，`tests/test_templates.py` +18。估计分别为 10 行、20 行，未超过两倍。原有断言均保留。
- 无前端、界面文案、判断规则或模型变更，跳过前端 lint、文案检查和判断回归。共享 rules 与 lint 未变。
