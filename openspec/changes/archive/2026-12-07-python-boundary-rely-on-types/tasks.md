# Tasks

## 1. 落法正文与测试

- [x] 1.1 在 `tests/test_templates.py` 把入口解析一句的断言片段改为「内部函数靠类型，可空字段照判，不再逐层判空、判类型」，并断言 ruff 一句同一行内含「继承共享的基础配置」与「`noqa`」；验证：`uv run pytest tests/test_templates.py` 此时失败在这两条断言上
- [x] 1.2 按 design 决策 1 与决策 3 改 `rules/python.md`；验证：`uv run pytest tests/test_templates.py` 全部通过，含 `test_resident_rules_stay_within_budget`；按同一口径实量合计为 10096

## 2. 版本

- [x] 2.1 `src/rulemason/__init__.py` 版本改为 `0.8.51`；验证：`uv run rulemason --version` 输出 0.8.51

## 3. 整体核对

- [x] 3.1 运行 `uv run ruff check .` 与 `uv run pytest`；验证：两条命令都无失败
- [x] 3.2 运行 `openspec validate python-boundary-rely-on-types --strict`；验证：通过

## Workflow follow-up

- 额外步骤：发版后在一个接入项目运行 `rulemason update`，让 AI 写一个读第三方 JSON 的新功能（含一个可选字段）和一个只透传的例子，核对入口有解析、可选字段仍判空、透传处不建数据类；只记录结果，不提交或推送。
- 用户确认后归档本 change，规格增量并入 `shared-code-style`。
