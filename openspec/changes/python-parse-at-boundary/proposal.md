# Proposal

## Why

一个接入项目反馈：新写的 Python 功能代码 `if` 很多。按条件类型统计三个新文件后，判空与判类型约占 `if` 总数的三分之一，是最大的一类；这些文件里配置与第三方数据以 `dict[str, Any]` 一路传到底，校验函数校验完只返回 `None`，后面的函数拿不到「已校验」的保证，只能再防一遍。

九条第 8 条要求「不为上游已保证的条件再加判断」，并以调用链里看得到的校验或类型声明为准。数据没有类型时，这个保证无从谈起，AI 补判断反而是在守规矩。这是同类问题第二次出现：上一次在存量清理里归为「改数据形状，另起 change」，当时新功能代码里还没有样本。

## What Changes

- `rules/python.md` 新增一条：新代码里要读字段的外部输入（请求体、配置、第三方响应）在入口解析成数据类或校验模型，内部函数不再逐层判空、判类型。
- `shared-code-style` 规格新增一条 requirement，写明这条落法及其边界：只透传不读字段的不解析、不点名校验库、对接存量时只在对接处解析一次。
- `tests/test_templates.py` 为新句子加断言；常驻规则字数预算测试照旧，上限不变。
- 版本升到 0.8.50。

## Non-goals

- 不做：把存量清理的「分支归类」搬进常驻规则。重复判断已由九条第 7 条覆盖。
- 不做：往 `lint/ruff-base.toml` 加 SIM / RET 等写法规则。反馈项目里只命中十几处，管不到判空与判类型。
- 不做：改 `skills/rulemason/cleanup.md`。存量代码改数据形状仍按它的「建议另起 change」处理。
- 不做：新增判断规则，或给这条落法配机械检查。
- 不做：把这条写进九条或 `rules/react.md`。目前只有 Python 的样本。
- 不做：改本仓库已有代码的数据形状。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `shared-code-style`: 新增一条 requirement，Python 落法要写明外部输入在入口解析成有类型的结构。

## Impact

- 共享正文：`rules/python.md`（常驻加载，合计字数从 10038 增到 10098，上限 10100）。
- 测试：`tests/test_templates.py`。
- 版本：`src/rulemason/__init__.py`。
- 接入项目：运行 `rulemason update` 后，AI 写新的 Python 代码按新落法执行；已有代码与 ruff 检查结果不变。
