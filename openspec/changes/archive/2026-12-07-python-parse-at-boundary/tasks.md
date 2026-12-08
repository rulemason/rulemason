# Tasks

## 1. 落法正文与测试

- [x] 1.1 在 `tests/test_templates.py` 断言 `rules/python.md` 含「在入口解析成数据类或校验模型」与「新代码里要读字段的外部输入」；验证：`uv run pytest tests/test_templates.py` 此时失败在这条断言上
- [x] 1.2 在 `rules/python.md` 加上 design 决策 2 的那一句，放在 encoding 一条之后；验证：`uv run pytest tests/test_templates.py` 全部通过，含 `test_resident_rules_stay_within_budget`（合计不超过 10100）

## 2. 版本

- [x] 2.1 `src/rulemason/__init__.py` 版本改为 `0.8.50`；验证：`uv run rulemason --version` 输出 0.8.50

## 3. 整体核对

- [x] 3.1 运行 `uv run ruff check .` 与 `uv run pytest`；验证：两条命令都无失败
- [x] 3.2 运行 `openspec validate python-parse-at-boundary --strict`；验证：通过

## Workflow follow-up

- 额外步骤：发版后在一个接入项目运行 `rulemason update`，让 AI 写一个读第三方 JSON 的新功能和一个只透传的例子，核对前者在入口解析、后者不建数据类；只记录结果，不提交或推送。
- 用户确认后归档本 change，规格增量并入 `shared-code-style`。
